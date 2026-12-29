#!/usr/bin/env python3
import binascii
import struct
from Crypto.Cipher import AES
from Crypto.Util import Counter

# ==== CONFIG ====
GUEK = bytes.fromhex("5913F89BDEDBF557D3A2C85442856C98")

# Our test frames from the Iskra AM550 with names
test_frames = [
    {
        'name': 'AA955737',  
        'hex': "96aa955737ab678a79a25a61dbd5b3ea67d2242b8627d2959b653af05440b345e3386cc5b04e5451a011b72038cf4492f5d304a2cd92caa58c932e2c",
        'desc': 'Frame with highest energy measurements'
    },
    {
        'name': 'B220ABE2',
        'hex': "96b220abe2e6f470b09c8a18a46d3da74ee745dfbbd24b845455132aba6133ca9328cc833ab7964b65b35ece721e882dc42d9cec3537d04cf9a15b", 
        'desc': 'Frame with medium-range values'
    },
    {
        'name': 'BAE64D62',
        'hex': "96bae64d625626667b0cb676fbdacb45713f62236aa8f43966d6b62166b88da5925429f225e75bf26b330f0a71a0d4a34c6d3a214491236c1a79ab",
        'desc': 'Frame with negative power values'
    }
]

# COSEM data types
COSEM_DATA_TYPES = {
    0x00: 'null-data',
    0x01: 'array', 
    0x02: 'structure',
    0x03: 'boolean',
    0x04: 'bit-string',
    0x05: 'double-long',          # 32-bit signed integer
    0x06: 'double-long-unsigned', # 32-bit unsigned integer  
    0x07: 'floating-point',       # 32-bit float
    0x08: 'real64',              # 64-bit double
    0x09: 'octet-string',
    0x0A: 'visible-string',
    0x0B: 'utf8-string',
    0x0C: 'bcd',
    0x0D: 'integer',             # 8-bit signed
    0x0E: 'long',                # 16-bit signed
    0x0F: 'unsigned',            # 8-bit unsigned
    0x10: 'long-unsigned',       # 16-bit unsigned
    0x11: 'compact-array',
    0x12: 'long64',              # 64-bit signed
    0x13: 'long64-unsigned',     # 64-bit unsigned
    0x14: 'enum',
    0x15: 'float32',             # 32-bit float (alternative)
    0x16: 'float64',             # 64-bit double (alternative)
    0x17: 'datetime',
    0x18: 'date',
    0x19: 'time'
}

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


# ==== COSEM Parser ====
def parse_cosem_data(data, offset=0):
    """Parse COSEM data starting at offset, return (value, bytes_consumed)"""
    if offset >= len(data):
        return None, 0
        
    data_type = data[offset]
    
    if data_type == 0x05:  # double-long (32-bit signed)
        if offset + 4 < len(data):
            value = int.from_bytes(data[offset+1:offset+5], 'big', signed=True)
            return value, 5
            
    elif data_type == 0x06:  # double-long-unsigned (32-bit unsigned)
        if offset + 4 < len(data):
            value = int.from_bytes(data[offset+1:offset+5], 'big', signed=False)
            return value, 5
            
    elif data_type == 0x07:  # floating-point (32-bit float)
        if offset + 4 < len(data):
            value = struct.unpack('>f', data[offset+1:offset+5])[0]
            return value, 5
            
    elif data_type == 0x10:  # long-unsigned (16-bit unsigned)
        if offset + 2 < len(data):
            value = int.from_bytes(data[offset+1:offset+3], 'big', signed=False)
            return value, 3
            
    elif data_type == 0x0E:  # long (16-bit signed)
        if offset + 2 < len(data):
            value = int.from_bytes(data[offset+1:offset+3], 'big', signed=True)
            return value, 3
            
    elif data_type == 0x0F:  # unsigned (8-bit)
        if offset + 1 < len(data):
            return data[offset+1], 2
            
    elif data_type == 0x0D:  # integer (8-bit signed)
        if offset + 1 < len(data):
            value = data[offset+1]
            if value > 127:
                value -= 256
            return value, 2
            
    elif data_type == 0x0A:  # visible-string
        if offset + 1 < len(data):
            length = data[offset + 1]
            if offset + 1 + length < len(data):
                text = data[offset+2:offset+2+length].decode('ascii', errors='ignore')
                return text, 2 + length
            
    elif data_type == 0x09:  # octet-string
        if offset + 1 < len(data):
            length = data[offset + 1]
            if offset + 1 + length < len(data):
                return data[offset+2:offset+2+length], 2 + length
    
    return None, 1

def analyze_cosem_frame(plaintext, frame_name):
    """Analyze a decrypted frame for COSEM structures and extract energy values"""
    print(f"\n🔍 COSEM ANALYSIS for Frame {frame_name}")
    print(f"   Data: {plaintext.hex()[:80]}{'...' if len(plaintext) > 40 else ''}")
    print(f"   Length: {len(plaintext)} bytes")
    
    # Look for our target values
    energy_candidates = []
    power_candidates = []
    
    # Parse through the data looking for COSEM structures  
    offset = 0
    while offset < len(plaintext):
        data_type = plaintext[offset]
        
        if data_type in COSEM_DATA_TYPES:
            value, consumed = parse_cosem_data(plaintext, offset)
            
            if value is not None and isinstance(value, (int, float)):
                type_name = COSEM_DATA_TYPES[data_type]
                print(f"   📊 Pos {offset:2d}: {type_name} = {value}")
                
                # Check for target energy value ~16384
                if isinstance(value, int):
                    if 16000 <= value <= 17000:
                        energy_candidates.append(f"🎯 ENERGY: {value} (pos {offset}) - matches ~16384!")
                    # Check scaled versions
                    elif 16000 <= value * 0.001 <= 17000:
                        energy_candidates.append(f"🎯 ENERGY (scaled): {value * 0.001:.3f} from {value} (pos {offset})")
                
                # Check for target power value ~0.12
                if isinstance(value, float):
                    if 0.10 <= value <= 0.15:
                        power_candidates.append(f"🎯 POWER: {value:.6f} (pos {offset}) - matches ~0.12!")
                elif isinstance(value, int):
                    # Check if it's power in different units
                    if 100 <= value <= 150:  # Could be 120 W = 0.12 kW
                        power_candidates.append(f"🎯 POWER (W→kW): {value/1000:.3f} from {value}W (pos {offset})")
                
                offset += consumed
            else:
                offset += 1
        else:
            offset += 1
    
    # Report findings
    if energy_candidates:
        print(f"   ✅ ENERGY CANDIDATES:")
        for ec in energy_candidates:
            print(f"      {ec}")
    
    if power_candidates: 
        print(f"   ✅ POWER CANDIDATES:")
        for pc in power_candidates:
            print(f"      {pc}")
    
    return energy_candidates, power_candidates

# ==== Modified decryptor for Iskra AM550 format ====
def decrypt_iskra(frame_info: dict, key: bytes):
    """
    Adapted version of Tom's algorithm for Iskra AM550 frames
    """
    print(f"[+] Processing frame: {frame.hex()}")
    print(f"[+] Frame length: {len(frame)} bytes")
    
    # Our frames don't have 0x7E delimiters, they start with security control
    if len(frame) < 17:
        raise ValueError("Frame too short")

    # Security control is first byte
    security_control = frame[0]
    print(f"[+] Security control: 0x{security_control:02X}")
    
    # Frame counter is bytes 1-4
    frame_counter = frame[1:5]
    print(f"[+] Frame counter: {frame_counter.hex()}")
    
    # --- Build Nonce (16 bytes, DLMS AES-CTR) ---
    # For Iskra AM550, we know the system title is "ISKRAAM5"
    nonce = bytearray(16)
    nonce[0:8] = b"ISKRAAM5"  # SystemTitle
    nonce[8:12] = frame_counter  # InvocationCounter
    nonce[15] = 0x02  # DLMS CTR spec byte

    # --- Ciphertext extraction ---
    # Skip security control + frame counter, exclude auth tag (last 12 bytes)
    ciphertext = frame[5:-12]
    
    print(f"[+] Nonce: {nonce.hex()}")
    print(f"[+] Ciphertext length: {len(ciphertext)} bytes")

    # --- AES-CTR decrypt with full 128-bit IV ---
    ctr = Counter.new(128, initial_value=int.from_bytes(nonce, 'big'))
    cipher = AES.new(key, AES.MODE_CTR, counter=ctr)
    plaintext = cipher.decrypt(ciphertext)

    print(f"[+] Plaintext: {plaintext.hex()}")

    # --- Basic pattern validation ---
    if len(plaintext) > 0 and plaintext[0] == 0x0F:
        print("[+] Starts with 0x0F - good DLMS pattern")
    else:
        print(f"[?] Starts with 0x{plaintext[0]:02X} - trying positional decode anyway")

    # --- Helper to convert bytes → int ---
    def bytes_to_int(data, start, length):
        if start < 0 or start + length > len(data):
            return 0
        v = 0
        for i in range(start, start + length):
            v = (v << 8) + data[i]
        return v

    # --- OBIS-style positional decoding (as in ESPHome) ---
    msglen = len(plaintext)
    print(f"[+] Message length for positional decode: {msglen}")
    
    if msglen > 40:
        print("\n--- Attempting positional OBIS decode ---")
        
        active_energy_pos_raw = bytes_to_int(plaintext, msglen - 4 - 5 * 7, 4)
        active_energy_neg_raw = bytes_to_int(plaintext, msglen - 4 - 5 * 6, 4)
        reactive_energy_pos_raw = bytes_to_int(plaintext, msglen - 4 - 5 * 5, 4)
        reactive_energy_neg_raw = bytes_to_int(plaintext, msglen - 4 - 5 * 4, 4)
        active_power_pos = bytes_to_int(plaintext, msglen - 4 - 5 * 3, 4)
        active_power_neg = bytes_to_int(plaintext, msglen - 4 - 5 * 2, 4)
        reactive_power_pos = bytes_to_int(plaintext, msglen - 4 - 5 * 1, 4)
        reactive_power_neg = bytes_to_int(plaintext, msglen - 4 - 5 * 0, 4)

        active_energy_pos = (active_energy_pos_raw % 1000000) / 1000.0
        active_energy_neg = (active_energy_neg_raw % 1000000) / 1000.0
        reactive_energy_pos = (reactive_energy_pos_raw % 1000000) / 1000.0
        reactive_energy_neg = (reactive_energy_neg_raw % 1000000) / 1000.0

        print(f"Active Energy +  : {active_energy_pos:.3f} kWh (raw: {active_energy_pos_raw})")
        print(f"Active Energy -  : {active_energy_neg:.3f} kWh (raw: {active_energy_neg_raw})")
        print(f"Reactive Energy +: {reactive_energy_pos:.3f} kVArh (raw: {reactive_energy_pos_raw})")
        print(f"Reactive Energy -: {reactive_energy_neg:.3f} kVArh (raw: {reactive_energy_neg_raw})")
        print(f"Active Power +   : {active_power_pos:.0f} W")
        print(f"Active Power -   : {active_power_neg:.0f} W")
        print(f"Reactive Power + : {reactive_power_pos:.0f} var")
        print(f"Reactive Power - : {reactive_power_neg:.0f} var")
        
        # Check if we found our target values
        target_energy = 16384
        target_power = 0.12
        
        print(f"\n--- Checking for target values ---")
        print(f"Looking for energy ~{target_energy} and power ~{target_power}")
        
        if abs(active_energy_pos - target_energy) < 100:
            print(f"🎯 Found target energy in Active Energy +: {active_energy_pos:.3f} ≈ {target_energy}")
        if abs(active_energy_neg - target_energy) < 100:
            print(f"🎯 Found target energy in Active Energy -: {active_energy_neg:.3f} ≈ {target_energy}")
            
        if abs(active_power_pos/1000 - target_power) < 0.1:
            print(f"🎯 Found target power in Active Power +: {active_power_pos/1000:.3f} kW ≈ {target_power}")
        if abs(active_power_neg/1000 - target_power) < 0.1:
            print(f"🎯 Found target power in Active Power -: {active_power_neg/1000:.3f} kW ≈ {target_power}")
            
    else:
        print("[!] Plaintext too short for OBIS positional decoding")
    
    # Also try different positional offsets in case the structure is different
    print(f"\n--- Alternative positional attempts ---")
    for offset in [-5, -3, -1, 0, 1, 3, 5]:
        if msglen > 30:
            try:
                test_val1 = bytes_to_int(plaintext, msglen - 10 + offset, 4)
                test_val2 = bytes_to_int(plaintext, msglen - 15 + offset, 4) 
                
                # Check for our target values with different scaling
                scaled_val1 = test_val1 / 1000.0
                scaled_val2 = test_val2 / 1000.0
                
                if abs(scaled_val1 - 16384) < 100:
                    print(f"🎯 Offset {offset}: Found energy candidate {scaled_val1:.3f} at pos {msglen - 10 + offset}")
                if abs(scaled_val1 - 0.12) < 0.1:
                    print(f"🎯 Offset {offset}: Found power candidate {scaled_val1:.6f} at pos {msglen - 10 + offset}")
                if abs(scaled_val2 - 16384) < 100:
                    print(f"🎯 Offset {offset}: Found energy candidate {scaled_val2:.3f} at pos {msglen - 15 + offset}")
                if abs(scaled_val2 - 0.12) < 0.1:
                    print(f"🎯 Offset {offset}: Found power candidate {scaled_val2:.6f} at pos {msglen - 15 + offset}")
                    
            except:
                continue

    return plaintext


# ==== Run test ====
if __name__ == "__main__":
    print("🔍 TESTING TOM'S ALGORITHM ON ISKRA AM550 FRAMES")
    print("=" * 60)
    
    for i, frame_hex in enumerate(test_frames, 1):
        print(f"\n{'='*20} FRAME {i} {'='*20}")
        frame = bytes.fromhex(frame_hex)
        try:
            decrypt_iskra(frame, GUEK)
        except Exception as e:
            print(f"[!] Error processing frame {i}: {e}")
            import traceback
            traceback.print_exc()