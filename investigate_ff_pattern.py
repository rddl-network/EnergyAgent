#!/usr/bin/env python3
"""
Investigate the relationship between FF endings and successful decryption
"""

import os
from Crypto.Cipher import AES
from Crypto.Util import Counter
import struct
import binascii

def parse_frame(frame_hex):
    """Parse HDLC frame structure"""
    frame_bytes = bytes.fromhex(frame_hex.replace(' ', ''))
    
    if len(frame_bytes) < 25:
        return None
        
    # Extract frame counter (bytes 21-24, big-endian)
    frame_counter = struct.unpack('>I', frame_bytes[21:25])[0]
    
    # Extract encrypted data (from byte 25 onwards)
    encrypted_data = frame_bytes[25:]
    
    return {
        'frame_counter': frame_counter,
        'encrypted_data': encrypted_data,
        'frame_bytes': frame_bytes,
        'total_length': len(frame_bytes),
        'ends_with_ff': frame_hex.strip().endswith('ff')
    }

def decrypt_frame(encrypted_data, frame_counter, customer_key):
    """Decrypt frame using AES-CTR"""
    try:
        # System title for ISKRA AM550
        system_title = b'ISKRAAM5'
        
        # Create IV: system_title + frame_counter (4 bytes, big-endian)
        iv = system_title + struct.pack('>I', frame_counter)
        
        # Initialize AES-CTR cipher
        counter = Counter.new(32, initial_value=0)  # 32-bit counter starting at 0
        cipher = AES.new(customer_key, AES.MODE_CTR, initial_value=iv, counter=counter)
        
        # Decrypt
        decrypted = cipher.decrypt(encrypted_data)
        
        return decrypted
    except Exception as e:
        return None

def analyze_cosem_data(data):
    """Quick check for OBIS 1.8.0 pattern"""
    obis_pattern = b'\x01\x08\x00'
    return obis_pattern in data

def main():
    print("🔍 INVESTIGATING FF ENDINGS VS DECRYPTION SUCCESS")
    print("=" * 60)
    
    customer_key = bytes.fromhex('5913F89BDEDBF557D3A2C85442856C98')
    
    # Read all frames
    with open('optimized_frames.log', 'r') as f:
        all_frames = [line.strip() for line in f if line.strip()]
    
    print(f"📊 Total frames: {len(all_frames)}")
    
    # Analyze all frames and categorize
    ff_successful = 0
    ff_failed = 0
    non_ff_successful = 0
    non_ff_failed = 0
    
    print("\n🔍 FRAME ANALYSIS:")
    print("-" * 40)
    
    for i, frame_hex in enumerate(all_frames):
        frame_data = parse_frame(frame_hex)
        if not frame_data:
            continue
        
        ends_with_ff = frame_data['ends_with_ff']
        
        # Decrypt frame
        decrypted = decrypt_frame(frame_data['encrypted_data'], frame_data['frame_counter'], customer_key)
        
        if decrypted and analyze_cosem_data(decrypted):
            # Successful decryption with meaningful data
            if ends_with_ff:
                ff_successful += 1
                if ff_successful <= 3:  # Show first 3 examples
                    print(f"✅ FF Frame {i+1:3d}: Counter {frame_data['frame_counter']:8x} - DECRYPTED")
            else:
                non_ff_successful += 1
                if non_ff_successful <= 3:  # Show first 3 examples
                    print(f"✅ Regular {i+1:3d}: Counter {frame_data['frame_counter']:8x} - DECRYPTED")
        else:
            # Failed decryption
            if ends_with_ff:
                ff_failed += 1
                if ff_failed <= 3:  # Show first 3 examples
                    print(f"❌ FF Frame {i+1:3d}: Counter {frame_data['frame_counter']:8x} - FAILED")
            else:
                non_ff_failed += 1
                if non_ff_failed <= 3:  # Show first 3 examples
                    print(f"❌ Regular {i+1:3d}: Counter {frame_data['frame_counter']:8x} - FAILED")
    
    print(f"\n📊 DECRYPTION RESULTS:")
    print("-" * 30)
    print(f"Frames ending with FF:")
    print(f"  ✅ Successful: {ff_successful}")
    print(f"  ❌ Failed:     {ff_failed}")
    print(f"  📊 Total:      {ff_successful + ff_failed}")
    print()
    print(f"Frames NOT ending with FF:")
    print(f"  ✅ Successful: {non_ff_successful}")
    print(f"  ❌ Failed:     {non_ff_failed}")
    print(f"  📊 Total:      {non_ff_successful + non_ff_failed}")
    
    print(f"\n🎯 CONCLUSIONS:")
    print("-" * 15)
    
    total_successful = ff_successful + non_ff_successful
    total_failed = ff_failed + non_ff_failed
    
    if ff_successful > 0:
        print(f"✅ Frames ending with FF CAN be successfully decrypted!")
        print(f"   Success rate for FF frames: {ff_successful}/{ff_successful + ff_failed} = {ff_successful/(ff_successful + ff_failed)*100:.1f}%")
    
    if non_ff_successful > 0:
        print(f"✅ Non-FF frames can also be decrypted!")
        print(f"   Success rate for non-FF frames: {non_ff_successful}/{non_ff_successful + non_ff_failed} = {non_ff_successful/(non_ff_successful + non_ff_failed)*100:.1f}%")
    
    if ff_successful > 0:
        print(f"\n💡 FF is NOT an abort indicator - it's part of valid frames!")
    else:
        print(f"\n💡 FF may indeed be an abort indicator")
    
    print(f"\n📈 Overall success rate: {total_successful}/{total_successful + total_failed} = {total_successful/(total_successful + total_failed)*100:.1f}%")

if __name__ == "__main__":
    main()