#!/usr/bin/env python3
import binascii
from Crypto.Cipher import AES
from Crypto.Util import Counter

# ==== CONFIG ====
GUEK = bytes.fromhex("5913F89BDEDBF557D3A2C85442856C98")  # Your key

# Your test frames (converted to full HDLC format for Tom's algorithm)
test_frames = [
    # Frame 1: AA955737
    "7E" + "96aa955737ab678a79a25a61dbd5b3ea67d2242b8627d2959b653af05440b345e3386cc5b04e5451a011b72038cf4492f5d304a2cd92caa58c932e2c" + "7E",
    # Frame 2: B220ABE2  
    "7E" + "96b220abe2e6f470b09c8a18a46d3da74ee745dfbbd24b845455132aba6133ca9328cc833ab7964b65b35ece721e882dc42d9cec3537d04cf9a15b" + "7E",
    # Frame 3: BAE64D62
    "7E" + "96bae64d625626667b0cb676fbdacb45713f62236aa8f43966d6b62166b88da5925429f225e75bf26b330f0a71a0d4a34c6d3a214491236c1a79ab" + "7E"
]


# ==== CRC16/X25 ====
def crc16_x25(data: bytes):
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            if crc & 1:
                crc = (crc >> 1) ^ 0x8408
            else:
                crc >>= 1
    return (~crc) & 0xFFFF


def parse_cosem_data_types(data: bytes):
    """Parse COSEM data types from decrypted payload"""
    print("\n🔍 PARSING COSEM DATA TYPES:")
    print(f"Raw data: {data.hex()}")
    
    results = []
    i = 0
    
    while i < len(data) - 1:
        data_type = data[i]
        
        # COSEM data type mapping
        type_names = {
            0x01: 'array',
            0x02: 'structure', 
            0x03: 'boolean',
            0x04: 'bit-string',
            0x05: 'double-long',
            0x06: 'double-long-unsigned',
            0x09: 'octet-string',
            0x0A: 'visible-string',
            0x0F: 'integer',
            0x10: 'long',
            0x11: 'unsigned',
            0x12: 'long-unsigned',
            0x13: 'long64-unsigned',
            0x16: 'float64'
        }
        
        if data_type in type_names:
            type_name = type_names[data_type]
            print(f"   📋 Position {i:2d}: Type 0x{data_type:02x} ({type_name})")
            
            try:
                # Try to parse the value based on type
                if data_type == 0x05:  # double-long (32-bit signed)
                    if i + 4 < len(data):
                        value = int.from_bytes(data[i+1:i+5], 'big', signed=True)
                        print(f"      💡 Value: {value}")
                        results.append(('double-long', value, i))
                        i += 5
                    else:
                        i += 1
                        
                elif data_type == 0x06:  # double-long-unsigned (32-bit unsigned)
                    if i + 4 < len(data):
                        value = int.from_bytes(data[i+1:i+5], 'big', signed=False)
                        print(f"      💡 Value: {value}")
                        results.append(('double-long-unsigned', value, i))
                        i += 5
                    else:
                        i += 1
                        
                elif data_type == 0x12:  # long-unsigned (16-bit unsigned)
                    if i + 2 < len(data):
                        value = int.from_bytes(data[i+1:i+3], 'big', signed=False)
                        print(f"      💡 Value: {value}")
                        results.append(('long-unsigned', value, i))
                        i += 3
                    else:
                        i += 1
                        
                elif data_type == 0x16:  # float64
                    if i + 8 < len(data):
                        import struct
                        value = struct.unpack('>d', data[i+1:i+9])[0]
                        print(f"      💡 Value: {value}")
                        results.append(('float64', value, i))
                        i += 9
                    else:
                        i += 1
                        
                elif data_type == 0x09 or data_type == 0x0A:  # octet-string or visible-string
                    if i + 1 < len(data):
                        length = data[i + 1]
                        if i + 1 + length < len(data):
                            string_data = data[i+2:i+2+length]
                            print(f"      💡 String ({length} bytes): {string_data.hex()}")
                            results.append((type_name, string_data, i))
                            i += 2 + length
                        else:
                            i += 1
                    else:
                        i += 1
                else:
                    i += 1
            except Exception as e:
                print(f"      ❌ Parse error: {e}")
                i += 1
        else:
            i += 1
    
    return results


# ==== Main decryptor adapted for Iskra frames ====
def decrypt_iskra_frame(frame_hex: str, key: bytes):
    print(f"\n🔍 ANALYZING FRAME: {frame_hex[:20]}...")
    
    # Remove 7E delimiters and convert to bytes 
    if frame_hex.startswith("7E") and frame_hex.endswith("7E"):
        frame_hex = frame_hex[2:-2]
    
    frame = bytes.fromhex(frame_hex.replace(" ", ""))
    
    print(f"Frame length: {len(frame)} bytes")
    print(f"Frame hex: {frame.hex()}")
    
    # For Iskra AM550, the structure should be:
    # [0]: Security Control (0x96)
    # [1:5]: Frame Counter (4 bytes)
    # [5:]: Encrypted payload + auth tag
    
    if len(frame) < 17:
        print("❌ Frame too short")
        return None
        
    security_control = frame[0]
    frame_counter = frame[1:5]
    
    print(f"Security Control: 0x{security_control:02x}")
    print(f"Frame Counter: {frame_counter.hex()}")
    
    # Try Tom's algorithm with 128-bit counter
    print("\n🧪 TRYING TOM'S ALGORITHM:")
    
    # Build nonce (16 bytes) - adapted for Iskra
    nonce = bytearray(16)
    nonce[0:8] = b"ISKRAAM5"  # System title for Iskra AM550
    nonce[8:12] = frame_counter  # Frame counter
    nonce[12:15] = b"\x00\x00\x00" 
    nonce[15] = 0x02  # DLMS CTR spec byte
    
    print(f"Nonce: {nonce.hex()}")
    
    # Extract ciphertext (everything except security control, frame counter, and auth tag)
    ciphertext = frame[5:-12]  # Assuming 12-byte auth tag
    
    print(f"Ciphertext length: {len(ciphertext)} bytes")
    
    # AES-CTR decrypt with full 128-bit IV
    try:
        ctr = Counter.new(128, initial_value=int.from_bytes(nonce, 'big'))
        cipher = AES.new(key, AES.MODE_CTR, counter=ctr)
        plaintext = cipher.decrypt(ciphertext)
        
        print(f"✅ Decrypted: {plaintext.hex()}")
        
        # Parse COSEM data types
        cosem_results = parse_cosem_data_types(plaintext)
        
        # Look for our target values in the parsed results
        print(f"\n🎯 SEARCHING FOR TARGET VALUES (16384, 0.12):")
        for data_type, value, position in cosem_results:
            if isinstance(value, (int, float)):
                if abs(value - 16384) < 10:
                    print(f"   ✅ Found ~16384: {value} ({data_type} at pos {position})")
                if isinstance(value, float) and abs(value - 0.12) < 0.01:
                    print(f"   ✅ Found ~0.12: {value} ({data_type} at pos {position})")
                if isinstance(value, float) and abs(value - 163.84) < 1:
                    print(f"   ✅ Found ~163.84: {value} ({data_type} at pos {position}) - could be 16384/100")
        
        return plaintext, cosem_results
        
    except Exception as e:
        print(f"❌ Tom's algorithm failed: {e}")
        return None, []


# ==== Run test ====
if __name__ == "__main__":
    print("🚀 TESTING TOM'S ALGORITHM ON ISKRA AM550 FRAMES")
    print("=" * 60)
    
    for i, frame_hex in enumerate(test_frames, 1):
        print(f"\n{'='*20} FRAME {i} {'='*20}")
        result = decrypt_iskra_frame(frame_hex, GUEK)
        
        if result[0] is not None:
            plaintext, cosem_results = result
            
            # Additional analysis
            print(f"\n📊 FRAME {i} SUMMARY:")
            print(f"   Decrypted {len(plaintext)} bytes")
            print(f"   Found {len(cosem_results)} COSEM data elements")
            
            # Try positional decoding like in Tom's algorithm
            if len(plaintext) > 40:
                print(f"\n🧪 TRYING POSITIONAL DECODING:")
                msglen = len(plaintext)
                
                try:
                    # Try Tom's positional algorithm
                    def bytes_to_int(data, start, length):
                        if start + length > len(data):
                            return 0
                        v = 0
                        for i in range(start, start + length):
                            v = (v << 8) + data[i]
                        return v
                    
                    active_energy_pos_raw = bytes_to_int(plaintext, msglen - 4 - 5 * 7, 4)
                    active_energy_neg_raw = bytes_to_int(plaintext, msglen - 4 - 5 * 6, 4)
                    active_power_pos = bytes_to_int(plaintext, msglen - 4 - 5 * 3, 4)
                    active_power_neg = bytes_to_int(plaintext, msglen - 4 - 5 * 2, 4)
                    
                    active_energy_pos = (active_energy_pos_raw % 1000000) / 1000.0
                    active_energy_neg = (active_energy_neg_raw % 1000000) / 1000.0
                    
                    print(f"   Active Energy +: {active_energy_pos:.3f} kWh (raw: {active_energy_pos_raw})")
                    print(f"   Active Energy -: {active_energy_neg:.3f} kWh (raw: {active_energy_neg_raw})")
                    print(f"   Active Power + : {active_power_pos:.0f} W")
                    print(f"   Active Power - : {active_power_neg:.0f} W")
                    
                    # Check if these match our targets
                    if abs(active_energy_pos - 16.384) < 0.1:
                        print(f"   🎯 FOUND! Active Energy matches 16384/1000 = 16.384")
                    if abs(active_power_pos/1000 - 0.12) < 0.01:
                        print(f"   🎯 FOUND! Active Power/1000 matches 0.12")
                        
                except Exception as e:
                    print(f"   ❌ Positional decoding failed: {e}")
        else:
            print(f"   ❌ Frame {i} decryption failed")