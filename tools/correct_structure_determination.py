#!/usr/bin/env python3
"""
Determine which structure interpretation is actually correct
"""

import binascii
from Crypto.Cipher import AES
from Crypto.Util import Counter
import struct

def determine_correct_approach():
    """Determine which approach actually produces valid DLMS data"""
    encryption_key = '5913F89BDEDBF557D3A2C85442856C98'
    
    with open('../optimized_frames.log', 'r') as f:
        all_frames = [line.strip() for line in f if line.strip()]
    
    print("🎯 DETERMINING THE CORRECT STRUCTURE INTERPRETATION")
    print("=" * 55)
    
    frame_hex = all_frames[0]
    frame_bytes = bytes.fromhex(frame_hex.replace(' ', ''))
    key = bytes.fromhex(encryption_key)
    
    print(f"🔍 DETAILED ANALYSIS OF FIRST FRAME:")
    print("-" * 37)
    print(f"Frame length: {len(frame_bytes)} bytes")
    print(f"Frame hex: {frame_hex}")
    print()
    
    # Method 1: My approach (counter at 20-21, encrypt from 22)
    my_counter = struct.unpack('>H', frame_bytes[20:22])[0]
    my_ciphertext = frame_bytes[22:]
    
    system_title = b"ISKRAAM5"
    my_nonce = system_title + frame_bytes[20:22] + b'\x00\x00\x30\x00\x00\x02'
    
    ctr1 = Counter.new(128, initial_value=1)
    cipher1 = AES.new(key, AES.MODE_CTR, counter=ctr1)
    cipher1.encrypt(b'\x00' * 16)  # Set nonce
    
    # Proper nonce setup
    nonce_int = int.from_bytes(my_nonce, 'big')
    ctr1 = Counter.new(128, initial_value=nonce_int)
    cipher1 = AES.new(key, AES.MODE_CTR, counter=ctr1)
    my_decrypted = cipher1.decrypt(my_ciphertext)
    
    print(f"🔹 MY APPROACH:")
    print(f"   Frame counter: {my_counter} (0x{frame_bytes[20:22].hex()})")
    print(f"   Nonce: {my_nonce.hex()}")
    print(f"   Ciphertext: {len(my_ciphertext)} bytes from position 22")
    print(f"   Decrypted: {len(my_decrypted)} bytes")
    print(f"   First 20 decrypted: {my_decrypted[:20].hex()}")
    
    # Method 2: User's approach (counter at 16-17, encrypt from 16)
    user_counter = struct.unpack('>H', frame_bytes[16:18])[0]
    info_end = len(frame_bytes) - 3
    user_ciphertext = frame_bytes[16:info_end]
    
    user_nonce = system_title + frame_bytes[16:18] + b'\x00\x00\x30\x00\x00\x02'
    
    nonce_int2 = int.from_bytes(user_nonce, 'big')
    ctr2 = Counter.new(128, initial_value=nonce_int2)
    cipher2 = AES.new(key, AES.MODE_CTR, counter=ctr2)
    user_decrypted = cipher2.decrypt(user_ciphertext)
    
    print(f"\n🔹 USER'S APPROACH:")
    print(f"   Frame counter: {user_counter} (0x{frame_bytes[16:18].hex()})")
    print(f"   Nonce: {user_nonce.hex()}")
    print(f"   Ciphertext: {len(user_ciphertext)} bytes from position 16")
    print(f"   Decrypted: {len(user_decrypted)} bytes")
    print(f"   First 20 decrypted: {user_decrypted[:20].hex()}")
    
    print(f"\n🧐 DLMS STRUCTURE ANALYSIS:")
    print("-" * 30)
    
    # Analyze both decrypted results for DLMS structure
    def analyze_dlms_structure(data, approach_name):
        print(f"\n📊 {approach_name} DLMS Analysis:")
        
        if len(data) < 10:
            print("   ❌ Too short for DLMS analysis")
            return False
        
        # Look for DLMS patterns
        valid_indicators = 0
        
        # Check for typical DLMS start patterns
        if data[0] in [0x0F, 0x1F, 0x30, 0x60, 0xE6]:  # Common DLMS start bytes
            print(f"   ✅ Valid DLMS start byte: 0x{data[0]:02x}")
            valid_indicators += 1
        else:
            print(f"   ❌ Invalid DLMS start byte: 0x{data[0]:02x}")
        
        # Look for invoke ID and priority
        if len(data) > 3:
            invoke_id = data[1]
            if 0x40 <= invoke_id <= 0x4F:  # Typical invoke ID range
                print(f"   ✅ Valid invoke ID: 0x{invoke_id:02x}")
                valid_indicators += 1
            else:
                print(f"   ⚠️  Unusual invoke ID: 0x{invoke_id:02x}")
        
        # Look for OBIS codes (0x01 0x00 patterns)
        obis_count = 0
        for i in range(len(data) - 5):
            if (data[i] == 0x01 and data[i+1] == 0x00 and 
                data[i+2] in [0x01, 0x02, 0x03, 0x20, 0x60] and
                data[i+3] == 0x08 and data[i+4] == 0x00):
                obis_count += 1
        
        if obis_count > 0:
            print(f"   ✅ Found {obis_count} OBIS code patterns")
            valid_indicators += 1
        else:
            print(f"   ❌ No OBIS code patterns found")
        
        # Look for energy values (15000-18000 range)
        energy_count = 0
        for i in range(len(data) - 3):
            try:
                val32 = struct.unpack('>I', data[i:i+4])[0]
                if 15000000 <= val32 <= 18000000:  # Energy in Wh
                    energy_count += 1
                val16 = struct.unpack('>H', data[i:i+2])[0]
                if 15000 <= val16 <= 18000:  # Energy in kWh
                    energy_count += 1
            except:
                pass
        
        if energy_count > 0:
            print(f"   ✅ Found {energy_count} potential energy values")
            valid_indicators += 1
        else:
            print(f"   ❌ No energy values in expected range")
        
        # Look for timestamps
        timestamp_count = 0
        for i in range(len(data) - 3):
            try:
                timestamp = struct.unpack('>I', data[i:i+4])[0]
                if 1577836800 < timestamp < 1893456000:  # 2020-2030 range
                    timestamp_count += 1
            except:
                pass
        
        if timestamp_count > 0:
            print(f"   ✅ Found {timestamp_count} potential timestamps")
            valid_indicators += 1
        else:
            print(f"   ❌ No timestamps in expected range")
        
        print(f"   📈 Validity score: {valid_indicators}/4")
        return valid_indicators >= 2
    
    my_valid = analyze_dlms_structure(my_decrypted, "MY APPROACH")
    user_valid = analyze_dlms_structure(user_decrypted, "USER'S APPROACH")
    
    print(f"\n🏆 FINAL VERDICT:")
    print("-" * 17)
    
    if my_valid and not user_valid:
        print("   ✅ MY APPROACH is correct!")
        print("   📍 Encryption starts at byte 22")
        print("   📍 Frame counter at bytes 20-21")
    elif user_valid and not my_valid:
        print("   ✅ USER'S APPROACH is correct!")
        print("   📍 Encryption starts at byte 16 (information field)")
        print("   📍 Frame counter at bytes 16-17")
    elif my_valid and user_valid:
        print("   🤔 BOTH approaches seem valid - need deeper analysis")
    else:
        print("   ❌ NEITHER approach produces clearly valid DLMS data")
        print("   🔧 Need to investigate other possibilities")
    
    # Try a corrected nonce approach
    print(f"\n🔧 CORRECTED NONCE EXPERIMENT:")
    print("-" * 33)
    
    # The issue might be in how I'm setting up the CTR mode
    # Let's try the standard approach
    
    # Method 3: Proper CTR with explicit nonce
    try:
        # Use my frame counter but proper CTR setup
        nonce_bytes = my_nonce[:12]  # First 12 bytes for nonce
        initial_counter = struct.unpack('>I', my_nonce[12:])[0]  # Last 4 bytes
        
        cipher3 = AES.new(key, AES.MODE_CTR, nonce=nonce_bytes, initial_value=initial_counter)
        corrected_decrypted = cipher3.decrypt(my_ciphertext)
        
        print(f"Corrected approach decrypted: {len(corrected_decrypted)} bytes")
        print(f"First 20 bytes: {corrected_decrypted[:20].hex()}")
        
        analyze_dlms_structure(corrected_decrypted, "CORRECTED APPROACH")
        
    except Exception as e:
        print(f"Corrected approach failed: {e}")

def main():
    determine_correct_approach()

if __name__ == "__main__":
    main()