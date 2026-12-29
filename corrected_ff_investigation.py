#!/usr/bin/env python3
"""
CORRECTED: Investigate FF endings with proper 2-byte frame counter
"""

import os
from Crypto.Cipher import AES
from Crypto.Util import Counter
import struct
import binascii

def parse_frame(frame_hex):
    """Parse HDLC frame structure with CORRECT 2-byte frame counter"""
    frame_bytes = bytes.fromhex(frame_hex.replace(' ', ''))
    
    if len(frame_bytes) < 25:
        return None
        
    # CORRECTED: Extract frame counter (bytes 20-21, big-endian 2-byte)
    frame_counter = struct.unpack('>H', frame_bytes[20:22])[0]
    
    # Extract encrypted data (from byte 22 onwards for 2-byte counter)
    encrypted_data = frame_bytes[22:]
    
    return {
        'frame_counter': frame_counter,
        'encrypted_data': encrypted_data,
        'frame_bytes': frame_bytes,
        'total_length': len(frame_bytes),
        'ends_with_ff': frame_hex.strip().endswith('ff')
    }

def decrypt_frame(encrypted_data, frame_counter, customer_key):
    """Decrypt frame using AES-CTR with 2-byte frame counter"""
    try:
        # System title for ISKRA AM550
        system_title = b'ISKRAAM5'
        
        # Create IV: system_title + frame_counter (2 bytes, big-endian, padded to 4)
        frame_counter_4byte = struct.pack('>I', frame_counter)  # Convert 2-byte to 4-byte
        iv = system_title + frame_counter_4byte
        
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
    print("🔍 CORRECTED: FF ENDINGS VS DECRYPTION (2-byte frame counter)")
    print("=" * 65)
    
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
    
    print("\n🔍 FRAME ANALYSIS (with correct 2-byte counter):")
    print("-" * 50)
    
    successful_ff_examples = []
    successful_non_ff_examples = []
    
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
                if len(successful_ff_examples) < 5:  # Collect examples
                    successful_ff_examples.append({
                        'frame_num': i + 1,
                        'counter': frame_data['frame_counter'],
                        'length': len(frame_hex)
                    })
            else:
                non_ff_successful += 1
                if len(successful_non_ff_examples) < 5:  # Collect examples
                    successful_non_ff_examples.append({
                        'frame_num': i + 1,
                        'counter': frame_data['frame_counter'],
                        'length': len(frame_hex)
                    })
        else:
            # Failed decryption
            if ends_with_ff:
                ff_failed += 1
            else:
                non_ff_failed += 1
    
    # Show examples
    print("✅ SUCCESSFUL FF FRAMES:")
    for ex in successful_ff_examples:
        print(f"   Frame {ex['frame_num']:3d}: Counter {ex['counter']:4x} | Length: {ex['length']} chars")
    
    print("\n✅ SUCCESSFUL NON-FF FRAMES:")
    for ex in successful_non_ff_examples:
        print(f"   Frame {ex['frame_num']:3d}: Counter {ex['counter']:4x} | Length: {ex['length']} chars")
    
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
        ff_success_rate = ff_successful/(ff_successful + ff_failed)*100 if (ff_successful + ff_failed) > 0 else 0
        print(f"✅ Frames ending with FF CAN be successfully decrypted!")
        print(f"   Success rate for FF frames: {ff_successful}/{ff_successful + ff_failed} = {ff_success_rate:.1f}%")
    
    if non_ff_successful > 0:
        non_ff_success_rate = non_ff_successful/(non_ff_successful + non_ff_failed)*100 if (non_ff_successful + non_ff_failed) > 0 else 0
        print(f"✅ Non-FF frames can also be decrypted!")
        print(f"   Success rate for non-FF frames: {non_ff_successful}/{non_ff_successful + non_ff_failed} = {non_ff_success_rate:.1f}%")
    
    if ff_successful > 0:
        print(f"\n💡 VERDICT: FF is NOT an abort indicator - it's part of valid DLMS frames!")
        print(f"    Both FF and non-FF frames contain valid encrypted data.")
    elif ff_failed > 0 and non_ff_successful > 0:
        print(f"\n💡 VERDICT: FF appears to be an abort/error indicator")
        print(f"    Only non-FF frames decrypt successfully.")
    else:
        print(f"\n💡 VERDICT: Inconclusive - need more investigation")
    
    overall_success_rate = total_successful/(total_successful + total_failed)*100 if (total_successful + total_failed) > 0 else 0
    print(f"\n📈 Overall success rate: {total_successful}/{total_successful + total_failed} = {overall_success_rate:.1f}%")

if __name__ == "__main__":
    main()