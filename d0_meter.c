// Erweiterter ESP32 Code: DLMS Session mit AARQ/AARE und UART Event Queue
// Voraussetzung: ESP32 muss AES-GCM unterstützen (via esp_crypto)

#include <stdio.h>
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/uart.h"
#include "driver/gpio.h"
#include "esp_log.h"
#include "esp_system.h"
#include "mbedtls/gcm.h"
#include "freertos/queue.h"
#include <inttypes.h>

#define TAG "D0_DLMS_SESSION"

#define GPIO_ACT_IR GPIO_NUM_15
#define GPIO_OUTPUT_PIN_SEL (1ULL << GPIO_ACT_IR)
#define D0_UART_NUM UART_NUM_1
#define D0_TXD_PIN GPIO_NUM_22
#define D0_RXD_PIN GPIO_NUM_23
#define D0_BUF_SIZE 8192

static bool dialog_mode_active = false;
static QueueHandle_t uart_queue;
static SemaphoreHandle_t session_mutex;

// Frame validation helper function
bool validate_dlms_frame(uint8_t *frame_data, size_t frame_len) {
    if (frame_len < 3) return false;  // Minimum frame size
    if (frame_data[0] != 0x7E || frame_data[frame_len-1] != 0x7E) return false;  // Flag validation
    
    // Basic HDLC structure validation
    if (frame_len < 6) return false;  // Need at least: flag + format + address + control + fcs + flag
    
    // Extract format field 
    uint8_t format = frame_data[1];
    
    // Check if this is a DLMS HDLC frame (0xA0) or encrypted response (0x3B, etc.)
    if ((format & 0xF0) == 0xA0) {
        // Standard DLMS HDLC frame - validate length
        uint16_t declared_length = ((format & 0x07) << 8) | frame_data[2];
        if (declared_length != frame_len - 2) {  // -2 for the flags
            ESP_LOGD(TAG, "Length mismatch: declared %d, actual %d", declared_length, frame_len - 2);
            return false;
        }
        return true;
    } else if (format == 0x3B) {
        // Encrypted DLMS response frame - Iskra AM550 specific format
        ESP_LOGD(TAG, "Encrypted DLMS frame detected: format=0x%02X", format);
        
        // Additional validation for encrypted frames
        if (frame_len >= 21) {
            // Check for expected header pattern in Iskra AM550
            // Bytes 2-17 should contain the standard header: 3D02A4B4F1DE003B284D4B5A5775034F02
            const uint8_t expected_header[] = {0x3D, 0x02, 0xA4, 0xB4, 0xF1, 0xDE, 0x00, 0x3B, 
                                             0x28, 0x4D, 0x4B, 0x5A, 0x57, 0x75, 0x03, 0x4F, 0x02};
            
            bool header_match = true;
            for (int i = 0; i < sizeof(expected_header); i++) {
                if (frame_data[2 + i] != expected_header[i]) {
                    header_match = false;
                    break;
                }
            }
            
            if (header_match) {
                ESP_LOGD(TAG, "✅ Valid Iskra AM550 encrypted frame header");
                
                // Check MSB/encryption flags
                uint8_t msb_byte = frame_data[19];
                if (msb_byte == 0x95) {
                    ESP_LOGD(TAG, "🔐 AES-GCM encrypted payload detected (MSB=0x95)");
                } else {
                    ESP_LOGD(TAG, "📝 MSB pattern: 0x%02X", msb_byte);
                }
                return true;
            } else {
                ESP_LOGD(TAG, "⚠️ Non-standard header in 0x3B frame");
                return true;  // Still accept, but flag as unusual
            }
        }
        return true;
    } else {
        // Other frame types (identification response, etc.)
        ESP_LOGD(TAG, "Non-DLMS frame detected: format=0x%02X", format);
        return true;
    }
}

// Analyze MSB patterns in Iskra AM550 frames to understand encryption status
void analyze_msb_pattern(uint8_t *frame_data, size_t frame_len) {
    if (frame_len < 21 || frame_data[1] != 0x3B) {
        return;  // Only analyze 0x3B frames with sufficient length
    }
    
    uint8_t msb_byte = frame_data[19];  // MSB at position 19 for 0x3B frames
    uint8_t control_byte = frame_data[20];  // Control byte follows MSB
    
    ESP_LOGI(TAG, "🔍 Frame Analysis:");
    ESP_LOGI(TAG, "   MSB byte: 0x%02X (%d%d%d%d %d%d%d%d)", 
             msb_byte,
             (msb_byte >> 7) & 1, (msb_byte >> 6) & 1, (msb_byte >> 5) & 1, (msb_byte >> 4) & 1,
             (msb_byte >> 3) & 1, (msb_byte >> 2) & 1, (msb_byte >> 1) & 1, msb_byte & 1);
    ESP_LOGI(TAG, "   Control: 0x%02X", control_byte);
    
    // Interpret MSB flags according to DLMS/COSEM
    if ((msb_byte >> 7) & 1) {
        ESP_LOGI(TAG, "   🔄 Continuation frame (MSB bit 7 = 1)");
    } else {
        ESP_LOGI(TAG, "   🏁 End frame (MSB bit 7 = 0)");
    }
    
    if ((msb_byte >> 4) & 1) {
        ESP_LOGI(TAG, "   🔐 Encryption enabled (bit 4 = 1)");
        ESP_LOGI(TAG, "   📋 Security Suite: DLMS Security Suite 1 (AES-GCM-128)");
    } else {
        ESP_LOGI(TAG, "   📝 No encryption (bit 4 = 0)");  
    }
    
    // Specific pattern analysis
    if (msb_byte == 0x95) {
        ESP_LOGI(TAG, "   🎯 CRITICAL: This is encrypted DLMS data!");
        ESP_LOGI(TAG, "   🔑 Requires AES-GCM decryption with correct keys");
        ESP_LOGI(TAG, "   📊 Pattern: 10010101 = Continuation + Encryption active");
    } else if (msb_byte == 0x03) {
        ESP_LOGI(TAG, "   📄 This appears to be plaintext DLMS data");
    } else {
        ESP_LOGI(TAG, "   ❓ Unknown MSB pattern - investigate further");
    }
}

// Improved invocation counter extraction
bool extract_invocation_counter(uint8_t *frame_data, size_t frame_len, uint32_t *counter) {
    if (!frame_data || !counter || frame_len < 20) {
        return false;
    }
    
    // Look for AARQ response pattern (0x61) or other DLMS APDUs
    size_t search_start = 10;  // Skip HDLC header
    size_t search_end = frame_len > 25 ? 25 : frame_len - 4;  // Leave room for counter
    
    for (size_t i = search_start; i < search_end; i++) {
        if (frame_data[i] == 0x61 && i + 7 < frame_len) {
            // Found potential AARQ response, extract counter
            *counter = (frame_data[i+4] << 24) | (frame_data[i+5] << 16) | 
                      (frame_data[i+6] << 8) | frame_data[i+7];
            ESP_LOGD(TAG, "Found counter at position %d: %" PRIu32, i+4, *counter);
            return true;
        }
        // Look for other DLMS security headers (0x30 prefix for encrypted data)
        else if (frame_data[i] == 0x30 && i + 3 < frame_len) {
            // Encrypted DLMS data, counter follows immediately
            *counter = (frame_data[i+1] << 24) | (frame_data[i+2] << 16) | 
                      (frame_data[i+3] << 8) | frame_data[i+4];
            ESP_LOGD(TAG, "Found encrypted counter at position %d: %" PRIu32, i+1, *counter);
            return true;
        }
    }
    
    return false;
}

// static const uint8_t DLMS_AES_KEY[16] = {
//     0x17, 0x44, 0xD0, 0xC3, 0x9E, 0xBE, 0xE3, 0x97,
//     0x53, 0xB2, 0x44, 0x6A, 0xF7, 0x56, 0x8A, 0xDE
// };

static uint8_t DLMS_AES_KEY[16] = {
    0xA7, 0x8F, 0x46, 0x24, 0x62, 0x1D, 0xE5, 0xEB,
    0x8A, 0x96, 0xDA, 0x77, 0x9E, 0x08, 0x10, 0x9C
};


//static const uint8_t SYSTEM_TITLE[8] = { 0x53, 0x4D, 0x53, 0x31, 0x30, 0x33, 0x30, 0x37 }; // SMS10307
static const uint8_t SYSTEM_TITLE[8] = { 0x49, 0x53, 0x31, 0x36, 0x31, 0x34, 0x36, 0x00 }; // IS16146
static uint32_t invocation_counter = 1;
static bool session_established = false;

// Session management with mutex protection
void reset_dlms_session(void) {
    if (xSemaphoreTake(session_mutex, pdMS_TO_TICKS(1000)) == pdTRUE) {
        session_established = false;
        invocation_counter = 1;  // Reset counter for new session
        ESP_LOGW(TAG, "DLMS session reset - will re-establish on next iteration");
        xSemaphoreGive(session_mutex);
    } else {
        ESP_LOGW(TAG, "Failed to acquire session mutex for reset");
    }
}

// Thread-safe session state getter
bool get_session_established(void) {
    bool state = false;
    if (xSemaphoreTake(session_mutex, pdMS_TO_TICKS(100)) == pdTRUE) {
        state = session_established;
        xSemaphoreGive(session_mutex);
    } else {
        ESP_LOGW(TAG, "Failed to acquire session mutex for read");
    }
    return state;
}

// Thread-safe session state setter
void set_session_established(bool state) {
    if (xSemaphoreTake(session_mutex, pdMS_TO_TICKS(1000)) == pdTRUE) {
        session_established = state;
        ESP_LOGI(TAG, "Session state changed to: %s", state ? "ESTABLISHED" : "NOT_ESTABLISHED");
        xSemaphoreGive(session_mutex);
    } else {
        ESP_LOGW(TAG, "Failed to acquire session mutex for write");
    }
}

void configure_gpio(void) {
    gpio_config_t io_conf = {
        .intr_type = GPIO_INTR_DISABLE,
        .mode = GPIO_MODE_OUTPUT,
        .pin_bit_mask = GPIO_OUTPUT_PIN_SEL,
        .pull_down_en = 0,
        .pull_up_en = 0
    };
    gpio_config(&io_conf);
    gpio_set_level(GPIO_ACT_IR, 0);
}

void init_uart_d0(void) {
    uart_config_t uart_config = {
        .baud_rate = 9600,
        .data_bits = UART_DATA_8_BITS,
        .parity = UART_PARITY_EVEN,
        .stop_bits = UART_STOP_BITS_1,
        .flow_ctrl = UART_HW_FLOWCTRL_DISABLE,
        .source_clk = UART_SCLK_DEFAULT
    };
    uart_driver_install(D0_UART_NUM, D0_BUF_SIZE * 2, D0_BUF_SIZE * 2, 20, &uart_queue, 0);
    uart_param_config(D0_UART_NUM, &uart_config);
    uart_set_pin(D0_UART_NUM, D0_TXD_PIN, D0_RXD_PIN, UART_PIN_NO_CHANGE, UART_PIN_NO_CHANGE);
}

void send_ident_request() {
    const char *ident_msg = "/?!\r\n";
    uart_write_bytes(D0_UART_NUM, ident_msg, strlen(ident_msg));
    ESP_LOGI(TAG, "Sent identification request.");
}

void send_aarq_request() {
    uint8_t aarq_frame[] = {
        0x7E, 0xA0, 0x15, 0x15, 0x01, 0x10, 0x00, 0x00,
        0xE6, 0xE6, 0x00,
        0x60, 0x11,
        0xA1, 0x09, 0x06, 0x07, 0x60, 0x85, 0x74, 0x05, 0x08, 0x01, 0x01,
        0x8A, 0x02, 0x07, 0x80,
        0xBE, 0x00,
        0x00, 0x00, 0x7E
    };
    uart_write_bytes(D0_UART_NUM, (const char *)aarq_frame, sizeof(aarq_frame));
    ESP_LOGI(TAG, "Sent AARQ request.");
}

void send_secured_get_request() {
    uint8_t plain_apdu[] = { 0xC0, 0x01, 0x02, 0x00, 0x03, 0x01, 0x00, 0x01, 0x08, 0x00, 0xFF, 0x02, 0x00 };
    uint8_t aad[] = { 0xE6, 0xE6, 0x00 };

    uint8_t iv[12];
    memcpy(iv, SYSTEM_TITLE, 8);
    iv[8] = (invocation_counter >> 24) & 0xFF;
    iv[9] = (invocation_counter >> 16) & 0xFF;
    iv[10] = (invocation_counter >> 8) & 0xFF;
    iv[11] = invocation_counter & 0xFF;

    uint8_t ciphertext[64];
    uint8_t tag[12];
    size_t ciphertext_len = sizeof(plain_apdu);

    mbedtls_gcm_context gcm;
    mbedtls_gcm_init(&gcm);
    mbedtls_gcm_setkey(&gcm, MBEDTLS_CIPHER_ID_AES, DLMS_AES_KEY, 128);
    mbedtls_gcm_crypt_and_tag(&gcm, MBEDTLS_GCM_ENCRYPT,
                              ciphertext_len, iv, sizeof(iv),
                              aad, sizeof(aad),
                              plain_apdu, ciphertext,
                              sizeof(tag), tag);

    mbedtls_gcm_free(&gcm);

    uint8_t frame[256];
    size_t pos = 0;
    frame[pos++] = 0x7E;
    frame[pos++] = 0xA0;
    frame[pos++] = 0x1F;
    frame[pos++] = 0x15;
    frame[pos++] = 0x01;
    frame[pos++] = 0x10;
    frame[pos++] = 0x00; frame[pos++] = 0x00;

    frame[pos++] = 0xE6; frame[pos++] = 0xE6; frame[pos++] = 0x00;

    frame[pos++] = 0x30;
    frame[pos++] = (invocation_counter >> 24) & 0xFF;
    frame[pos++] = (invocation_counter >> 16) & 0xFF;
    frame[pos++] = (invocation_counter >> 8) & 0xFF;
    frame[pos++] = invocation_counter & 0xFF;

    memcpy(&frame[pos], ciphertext, ciphertext_len);
    pos += ciphertext_len;

    memcpy(&frame[pos], tag, sizeof(tag));
    pos += sizeof(tag);

    frame[pos++] = 0x00; frame[pos++] = 0x00;
    frame[pos++] = 0x7E;

    uart_write_bytes(D0_UART_NUM, (const char *)frame, pos);
    ESP_LOGI(TAG, "Sent secured GET request for OBIS 1.8.0.");

    invocation_counter++;
}

// Process a complete frame once extracted
void process_complete_frame(uint8_t *frame_data, size_t frame_len) {
    if (!validate_dlms_frame(frame_data, frame_len)) {
        ESP_LOGW(TAG, "Invalid frame structure - discarding %d bytes.", frame_len);
        return;
    }
    
    // Check frame type based on format byte
    uint8_t format = frame_data[1];
    
    if ((format & 0xF0) == 0xA0) {
        ESP_LOGI(TAG, "Captured DLMS HDLC Frame [%d bytes]:", frame_len);
        ESP_LOG_BUFFER_HEX(TAG, frame_data, frame_len);

        // Improved counter extraction for DLMS frames
        uint32_t extracted_counter;
        if (extract_invocation_counter(frame_data, frame_len, &extracted_counter)) {
            invocation_counter = extracted_counter;
            ESP_LOGI(TAG, "Synchronized invocation counter: %" PRIu32, invocation_counter);
        } else {
            ESP_LOGD(TAG, "No invocation counter found in this frame");
        }
    } else if (format == 0x3B) {
        ESP_LOGI(TAG, "Captured Encrypted DLMS Response [%d bytes]:", frame_len);
        ESP_LOG_BUFFER_HEX(TAG, frame_data, frame_len);
        
        // Detailed MSB analysis for Iskra AM550 frames
        analyze_msb_pattern(frame_data, frame_len);
        
        ESP_LOGI(TAG, "Received encrypted response - decryption needed to read OBIS data");
    } else {
        ESP_LOGI(TAG, "Captured Non-DLMS Frame [%d bytes]:", frame_len);
        // For non-DLMS frames, try to display as ASCII if printable
        bool is_ascii = true;
        for (int j = 1; j < frame_len - 1; j++) {
            if (frame_data[j] < 0x20 || frame_data[j] > 0x7E) {
                is_ascii = false;
                break;
            }
        }
        if (is_ascii && frame_len > 3) {
            ESP_LOGI(TAG, "ASCII Content: %.*s", frame_len - 2, &frame_data[1]);
        } else {
            ESP_LOG_BUFFER_HEX(TAG, frame_data, frame_len);
        }
    }
}

void uart_event_task(void *pvParameters) {
    uart_event_t event;
    uint8_t frame_buffer[4096];
    size_t frame_pos = 0;
    bool in_frame = false;
    TickType_t frame_start_time = 0;
    const TickType_t FRAME_TIMEOUT_MS = pdMS_TO_TICKS(5000);  // 5 second timeout
    
    // Buffer for accumulating all received data
    static uint8_t continuous_buffer[8192];
    static size_t continuous_pos = 0;

    while (1) {
        // Check for frame timeout
        if (in_frame && (xTaskGetTickCount() - frame_start_time) > FRAME_TIMEOUT_MS) {
            ESP_LOGW(TAG, "Frame timeout - resetting parser state (was parsing %d bytes)", frame_pos);
            in_frame = false;
            frame_pos = 0;
        }
        
        if (xQueueReceive(uart_queue, (void *)&event, (TickType_t)portMAX_DELAY)) {
            if (event.type == UART_DATA && event.size > 0) {
                uint8_t rx_buf[1024];
                
                // Check for potential buffer overflow
                if (event.size > sizeof(rx_buf)) {
                    ESP_LOGW(TAG, "UART buffer overflow warning: %d bytes available, only reading %d", 
                             event.size, sizeof(rx_buf));
                }
                
                int len = uart_read_bytes(D0_UART_NUM, rx_buf, sizeof(rx_buf), 10 / portTICK_PERIOD_MS);
                
                // Verify we read what we expected
                if (len != event.size && event.size <= sizeof(rx_buf)) {
                    ESP_LOGW(TAG, "UART read size mismatch: expected %d, got %d", event.size, len);
                }

                // Add received data to continuous buffer
                if (continuous_pos + len < sizeof(continuous_buffer)) {
                    memcpy(&continuous_buffer[continuous_pos], rx_buf, len);
                    continuous_pos += len;
                } else {
                    ESP_LOGW(TAG, "Continuous buffer overflow - resetting buffer");
                    continuous_pos = 0;
                    continue;
                }

                // Process complete frames from continuous buffer
                size_t search_start = 0;
                while (search_start < continuous_pos) {
                    // Look for frame start (0x7E)
                    size_t frame_start_idx = search_start;
                    bool found_start = false;
                    
                    for (size_t i = search_start; i < continuous_pos; i++) {
                        if (continuous_buffer[i] == 0x7E) {
                            frame_start_idx = i;
                            found_start = true;
                            break;
                        }
                    }
                    
                    if (!found_start) {
                        // No more frame starts found
                        break;
                    }
                    
                    // Look for frame end (next 0x7E after start)
                    size_t frame_end_idx = 0;
                    bool found_end = false;
                    
                    for (size_t i = frame_start_idx + 1; i < continuous_pos; i++) {
                        if (continuous_buffer[i] == 0x7E) {
                            frame_end_idx = i;
                            found_end = true;
                            break;
                        }
                    }
                    
                    if (!found_end) {
                        // Incomplete frame - wait for more data
                        break;
                    }
                    
                    // Extract complete frame (including both 0x7E markers)
                    size_t frame_length = frame_end_idx - frame_start_idx + 1;
                    
                    // Validate minimum frame size
                    if (frame_length >= 3) {
                        uint8_t extracted_frame[256];
                        if (frame_length <= sizeof(extracted_frame)) {
                            memcpy(extracted_frame, &continuous_buffer[frame_start_idx], frame_length);
                            process_complete_frame(extracted_frame, frame_length);
                        } else {
                            ESP_LOGW(TAG, "Frame too large (%d bytes) - skipping", frame_length);
                        }
                    } else {
                        ESP_LOGW(TAG, "Frame too small (%d bytes) - skipping", frame_length);
                    }
                    
                    // Move search position past this frame
                    search_start = frame_end_idx + 1;
                }
                
                // Remove processed data from continuous buffer
                if (search_start > 0 && search_start < continuous_pos) {
                    size_t remaining = continuous_pos - search_start;
                    memmove(continuous_buffer, &continuous_buffer[search_start], remaining);
                    continuous_pos = remaining;
                } else if (search_start >= continuous_pos) {
                    // All data processed
                    continuous_pos = 0;
                }
                
                // Prevent buffer from growing indefinitely
                if (continuous_pos > sizeof(continuous_buffer) * 0.8) {
                    ESP_LOGW(TAG, "Continuous buffer getting full (%d bytes) - clearing old data", continuous_pos);
                    continuous_pos = continuous_pos / 2;  // Keep only recent half
                    memmove(continuous_buffer, &continuous_buffer[continuous_pos], continuous_pos);
                }
            }
        }
    }
}

void smart_meter_task(void *pvParameters) {
    ESP_LOGI(TAG, "Waiting 5 seconds for IR-Head positioning...");
    vTaskDelay(pdMS_TO_TICKS(5000));

    ESP_LOGI(TAG, "Starting smart meter dialog session...");
    dialog_mode_active = true;
    

    
    //while (1) {
        if (dialog_mode_active) {
            gpio_set_level(GPIO_ACT_IR, 1);
            vTaskDelay(pdMS_TO_TICKS(50));

            if (!get_session_established()) {
                // Session establishment phase (only done once or after errors)
                ESP_LOGI(TAG, "Establishing DLMS session...");
                
                send_ident_request();
                vTaskDelay(pdMS_TO_TICKS(3000));  // Wait for ident response

                send_aarq_request();
                vTaskDelay(pdMS_TO_TICKS(3000));  // Wait for AARE response
                
                set_session_established(true);
                ESP_LOGI(TAG, "DLMS session established, starting data polling...");
            }
            
            // Data polling phase (continuous)
            send_secured_get_request();
            vTaskDelay(pdMS_TO_TICKS(5000));  // Wait for response
            
            // TODO: Add response validation here
            // If no valid response received, could reset session
            
            // Optional: Send different OBIS codes
            // send_get_request_for_obis("1.7.0");  // Current power
            // send_get_request_for_obis("32.7.0"); // Voltage
            
            // Keep IR active between requests for continuous communication
            gpio_set_level(GPIO_ACT_IR, 0);  // Comment out to keep session alive
            vTaskDelay(pdMS_TO_TICKS(10000)); // Poll every 10 seconds
            
        } else {
            set_session_established(false);  // Reset session state
            gpio_set_level(GPIO_ACT_IR, 0);
            vTaskDelay(pdMS_TO_TICKS(1000));
        }
    //}
}

void app_main(void) {
    configure_gpio();
    init_uart_d0();

    // Create mutex for session state protection
    session_mutex = xSemaphoreCreateMutex();
    if (session_mutex == NULL) {
        ESP_LOGE(TAG, "Failed to create session mutex");
        return;
    }

    xTaskCreate(uart_event_task, "uart_event_task", 8192, NULL, 6, NULL);
    //xTaskCreate(smart_meter_task, "smart_meter_task", 8192, NULL, 5, NULL);
    smart_meter_task(NULL);
}
