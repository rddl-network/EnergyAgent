#!/usr/bin/env python3

"""
Focused COSEM parser to find OBIS values 16384 and 0.12 in Iskra AM550 frames
"""

import binascii
import struct
from typing import Dict, List, Tuple, Any, Optional
from Crypto.Cipher import AES
from Crypto.Util import Counter

def decrypt_iskra_frame_focused(frame_hex: str) -> bytes:
    """Decrypt using Tom's algorithm with 128-bit counter from 1"""
    
    frame_bytes = bytes.fromhex(frame_hex)
    security_control = frame_bytes[1]
    frame_counter = frame_bytes[2:6]
    ciphertext = frame_bytes[6:-2]
    
    encryption_key = bytes.fromhex("5913F89BDEDBF557D3A2C85442856C98")
    system_title = b"ISKRAAM5"
    
    # Construct nonce: SystemTitle(8) + FrameCounter(4) + SecurityControl(1) + Padding(3)
    nonce = system_title + frame_counter + bytes([security_control]) + b'\x00\x00\x02'
    
    # Create 128-bit counter starting from 1 (Tom's algorithm)
    ctr = Counter.new(128, initial_value=1)
    cipher = AES.new(encryption_key, AES.MODE_CTR, counter=ctr)
    
    return cipher.decrypt(ciphertext)

def analyze_for_target_values(data: bytes, frame_name: str) -> None:
    """Look for target values 16384 and 0.12 in various encodings"""
    
    print(f"\n🎯 ANALYZING {frame_name} FOR TARGET VALUES")
    print(f"Data length: {len(data)} bytes")
    print(f"Raw hex: {data.hex()}")
    
    found_values = []
    
    # 1. Look for 16384 (0x4000) as 16-bit big-endian
    for i in range(len(data) - 1):
        if data[i:i+2] == b'\x40\x00':
            value = struct.unpack('>H', data[i:i+2])[0]
            found_values.append(f"🎯 Found 16384 at byte {i}: 0x4000 (16-bit BE)")
            print(f"   Context: ...{data[max(0,i-4):i+6].hex()}...")
    
    # 2. Look for 16384 as 32-bit values
    for i in range(len(data) - 3):
        value32_be = struct.unpack('>I', data[i:i+4])[0]
        value32_le = struct.unpack('<I', data[i:i+4])[0]
        
        if value32_be == 16384:
            found_values.append(f"🎯 Found 16384 at byte {i}: {data[i:i+4].hex()} (32-bit BE)")
            print(f"   Context: ...{data[max(0,i-4):i+8].hex()}...")
        elif value32_le == 16384:
            found_values.append(f"🎯 Found 16384 at byte {i}: {data[i:i+4].hex()} (32-bit LE)")
            print(f"   Context: ...{data[max(0,i-4):i+8].hex()}...")
        
        # Check for scaled versions (multiply by common scaling factors)
        for scale in [1, 100, 1000, 10000]:
            scaled_target = 16384 * scale
            if value32_be == scaled_target:
                found_values.append(f"🎯 Found 16384*{scale}={scaled_target} at byte {i}: {data[i:i+4].hex()} (32-bit BE)")
            elif value32_le == scaled_target:
                found_values.append(f"🎯 Found 16384*{scale}={scaled_target} at byte {i}: {data[i:i+4].hex()} (32-bit LE)")
    
    # 3. Look for 0.12 as IEEE 754 float32 
    float32_012_bytes = struct.pack('>f', 0.12)  # Big-endian
    float32_012_bytes_le = struct.pack('<f', 0.12)  # Little-endian
    
    for i in range(len(data) - 3):
        if data[i:i+4] == float32_012_bytes:
            found_values.append(f"🎯 Found 0.12 at byte {i}: {data[i:i+4].hex()} (float32 BE)")
            print(f"   Context: ...{data[max(0,i-4):i+8].hex()}...")
        elif data[i:i+4] == float32_012_bytes_le:
            found_values.append(f"🎯 Found 0.12 at byte {i}: {data[i:i+4].hex()} (float32 LE)")
            print(f"   Context: ...{data[max(0,i-4):i+8].hex()}...")
    
    # 4. Look for 0.12 as scaled integers
    for scale in [100, 1000, 10000, 100000]:
        scaled_012 = int(0.12 * scale)
        
        # Check 16-bit values
        for i in range(len(data) - 1):
            value16_be = struct.unpack('>H', data[i:i+2])[0]
            value16_le = struct.unpack('<H', data[i:i+2])[0]
            
            if value16_be == scaled_012:
                actual_value = value16_be / scale
                found_values.append(f"🎯 Found 0.12 at byte {i}: {scaled_012} (scaled by {scale}) = {actual_value}")
            elif value16_le == scaled_012:
                actual_value = value16_le / scale
                found_values.append(f"🎯 Found 0.12 at byte {i}: {scaled_012} (scaled by {scale}) = {actual_value}")
        
        # Check 32-bit values
        for i in range(len(data) - 3):
            value32_be = struct.unpack('>I', data[i:i+4])[0]
            value32_le = struct.unpack('<I', data[i:i+4])[0]
            
            if value32_be == scaled_012:
                actual_value = value32_be / scale
                found_values.append(f"🎯 Found 0.12 at byte {i}: {scaled_012} (scaled by {scale}) = {actual_value}")
            elif value32_le == scaled_012:
                actual_value = value32_le / scale
                found_values.append(f"🎯 Found 0.12 at byte {i}: {scaled_012} (scaled by {scale}) = {actual_value}")
    
    # 5. Look for patterns around known positions
    print(f"\n🔍 DETAILED VALUE ANALYSIS:")
    
    # Parse all 16-bit values
    print(f"📋 All 16-bit values (big-endian):")
    for i in range(0, len(data) - 1, 2):
        if i + 1 < len(data):
            value = struct.unpack('>H', data[i:i+2])[0]
            if value > 10000 and value < 20000:  # Near our target
                print(f"   Byte {i:2d}: {value:5d} (0x{value:04x}) - NEAR TARGET!")
            elif value < 1000:  # Could be scaled 0.12
                scaled_check = value / 100.0
                if abs(scaled_check - 0.12) < 0.01:
                    print(f"   Byte {i:2d}: {value:5d} -> {scaled_check:.3f} - POSSIBLE 0.12!")
    
    # Parse all 32-bit values
    print(f"\n📋 All 32-bit values (big-endian, showing values near targets):")
    for i in range(0, len(data) - 3, 4):
        if i + 3 < len(data):
            value = struct.unpack('>I', data[i:i+4])[0]
            if abs(value - 16384) < 1000:  # Close to target
                print(f"   Byte {i:2d}: {value:8d} (0x{value:08x}) - CLOSE TO 16384!")
            elif value < 10000:  # Could be scaled
                for scale in [100, 1000, 10000]:
                    scaled = value / scale
                    if abs(scaled - 0.12) < 0.01:
                        print(f"   Byte {i:2d}: {value:8d} -> {scaled:.4f} - POSSIBLE 0.12!")
    
    if found_values:
        print(f"\n✅ FOUND TARGET VALUES:")
        for value in found_values:
            print(f"   {value}")
    else:
        print(f"\n❌ No exact target values found")
    
    # Look for OBIS code patterns
    print(f"\n🔍 SEARCHING FOR OBIS CODE CONTEXT:")
    hex_data = data.hex()
    
    # OBIS 1.8.0 = 01 08 00 00 FF
    obis_180_patterns = ["01080000ff", "0108000ff", "010800ff"]
    # OBIS 1.7.0 = 01 07 00 00 FF  
    obis_170_patterns = ["01070000ff", "0107000ff", "010700ff"]
    
    for pattern in obis_180_patterns:
        pos = hex_data.find(pattern)
        if pos >= 0:
            byte_pos = pos // 2
            print(f"   📍 Found OBIS 1.8.0 pattern '{pattern}' at byte {byte_pos}")
            # Look at data following the OBIS code
            if byte_pos + len(pattern)//2 + 8 < len(data):
                following_data = data[byte_pos + len(pattern)//2:byte_pos + len(pattern)//2 + 8]
                print(f"      Following data: {following_data.hex()}")
                
                # Try to parse following data as various formats
                if len(following_data) >= 4:
                    val32 = struct.unpack('>I', following_data[:4])[0]
                    print(f"      As 32-bit BE: {val32}")
                    
    for pattern in obis_170_patterns:
        pos = hex_data.find(pattern)
        if pos >= 0:
            byte_pos = pos // 2
            print(f"   📍 Found OBIS 1.7.0 pattern '{pattern}' at byte {byte_pos}")
            # Look at data following the OBIS code
            if byte_pos + len(pattern)//2 + 8 < len(data):
                following_data = data[byte_pos + len(pattern)//2:byte_pos + len(pattern)//2 + 8]
                print(f"      Following data: {following_data.hex()}")
                
                # Try to parse following data as various formats
                if len(following_data) >= 4:
                    val32 = struct.unpack('>I', following_data[:4])[0]
                    print(f"      As 32-bit BE: {val32}")
                    val_float = struct.unpack('>f', following_data[:4])[0]
                    print(f"      As float32 BE: {val_float}")

if __name__ == "__main__":
    # Test frames
    test_frames = [
        ("Frame 1", "96aa955737ab678a79a25a61dbd5b3ea67d2242b8627d2959b653af05440b345e3386cc5b04e5451a011b72038cf4492f5d304a2cd92caa58c932e2c"),
        ("Frame 2", "96b220abe2e6f470b09c8a18a46d3da74ee745dfbbd24b845455132aba6133ca9328cc833ab7964b65b35ece721e882dc42d9cec3537d04cf9a15b"),
        ("Frame 3", "96bae64d625626667b0cb676fbdacb45713f62236aa8f43966d6b62166b88da5925429f225e75bf26b330f0a71a0d4a34c6d3a214491236c1a79ab")
    ]
    
    print("🚀 FOCUSED SEARCH FOR TARGET VALUES 16384 AND 0.12")
    print("=" * 70)
    
    for frame_name, frame_hex in test_frames:
        print(f"\n{'='*20} {frame_name} {'='*20}")
        
        try:
            decrypted = decrypt_iskra_frame_focused(frame_hex)
            analyze_for_target_values(decrypted, frame_name)
        except Exception as e:
            print(f"❌ Error processing {frame_name}: {e}")
    
    print(f"\n🎯 SUMMARY:")
    print(f"   Target 1: 16384 (OBIS 1.8.0 - Active Energy Total)")
    print(f"   Target 2: 0.12 (OBIS 1.7.0 - Active Power)")
    print(f"   Searched in multiple encodings: 16-bit, 32-bit, float32, scaled integers")