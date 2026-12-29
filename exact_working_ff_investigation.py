#!/usr/bin/env python3
"""
EXACT COPY of working decryption approach to investigate FF endings
"""

import binascii
from typing import Dict, List, Tuple, Any, Optional
from Crypto.Cipher import AES
from Crypto.Util import Counter
import struct
from datetime import datetime

def parse_frame_correctly(frame_hex: str, encryption_key: str) -> Optional[Dict]:
    """Parse frame using the EXACT same approach as corrected_frame_analysis.py"""
    
    try:
        frame_hex_clean = frame_hex.replace(' ', '')
        frame_bytes = bytes.fromhex(frame_hex_clean)
        
        if len(frame_bytes) < 23:  # Need at least header + frame counter + some data
            return None
            
        key = bytes.fromhex(encryption_key)
        
        # Correct HDLC structure based on our analysis:
        # Bytes 0-19: HDLC header (constant)
        # Bytes 20-21: Frame counter (2 bytes, varies)
        # Bytes 22 onwards: Encrypted data
        
        frame_counter = frame_bytes[20:22]  # 2-byte frame counter
        security_control = 0x30  # Fixed value based on DLMS spec
        ciphertext = frame_bytes[22:]  # Everything after frame counter
        
        # Construct nonce: system_title + frame_counter + security_control + padding
        system_title = b"ISKRAAM5"
        
        # Try different nonce constructions
        nonce_variants = [
            system_title + frame_counter + b'\x00\x00' + bytes([security_control]) + b'\x00\x00\x02',
            system_title + frame_counter + bytes([security_control]) + b'\x00\x00\x02',
            system_title + b'\x00\x00' + frame_counter + bytes([security_control]) + b'\x00\x00\x02',
        ]
        
        frame_counter_int = struct.unpack('>H', frame_counter)[0]  # Big-endian 16-bit
        
        for nonce in nonce_variants:
            try:
                ctr = Counter.new(128, initial_value=1)
                cipher = AES.new(key, AES.MODE_CTR, counter=ctr)
                decrypted = cipher.decrypt(ciphertext)
                
                return {
                    'frame_counter': frame_counter.hex(),
                    'frame_counter_int': frame_counter_int,
                    'security_control': security_control,
                    'decrypted': decrypted,
                    'decrypted_hex': decrypted.hex(),
                    'ciphertext_length': len(ciphertext),
                    'nonce': nonce.hex(),
                    'nonce_length': len(nonce),
                    'ends_with_ff': frame_hex.strip().endswith('ff')
                }
            except Exception as e:
                continue
                
        return None
        
    except Exception as e:
        return None

def has_meaningful_data(decrypted_data: bytes) -> bool:
    """Check if decrypted data contains meaningful COSEM/OBIS patterns"""
    # Look for OBIS 1.8.0 pattern
    obis_pattern = b'\x01\x08\x00'
    return obis_pattern in decrypted_data

def main():
    print("🔍 FF INVESTIGATION WITH EXACT WORKING DECRYPTION")
    print("=" * 55)
    
    encryption_key = '5913F89BDEDBF557D3A2C85442856C98'
    
    # Read all frames
    with open('optimized_frames.log', 'r') as f:
        all_frames = [line.strip() for line in f if line.strip()]
    
    print(f"📊 Total frames: {len(all_frames)}")
    
    # Analyze all frames
    ff_successful = 0
    ff_failed = 0
    non_ff_successful = 0
    non_ff_failed = 0
    
    successful_ff_examples = []
    successful_non_ff_examples = []
    
    print("\n🔍 ANALYZING WITH WORKING DECRYPTION METHOD:")
    print("-" * 50)
    
    for i, frame_hex in enumerate(all_frames):
        ends_with_ff = frame_hex.strip().endswith('ff')
        
        # Parse and decrypt using working method
        result = parse_frame_correctly(frame_hex, encryption_key)
        
        if result and has_meaningful_data(result['decrypted']):
            # Successful decryption
            if ends_with_ff:
                ff_successful += 1
                if len(successful_ff_examples) < 5:
                    successful_ff_examples.append({
                        'frame_num': i + 1,
                        'counter': result['frame_counter_int'],
                        'length': len(frame_hex)
                    })
            else:
                non_ff_successful += 1
                if len(successful_non_ff_examples) < 5:
                    successful_non_ff_examples.append({
                        'frame_num': i + 1,
                        'counter': result['frame_counter_int'],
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
    
    if ff_successful + ff_failed > 0:
        ff_success_rate = ff_successful / (ff_successful + ff_failed) * 100
        print(f"  📈 Success rate: {ff_success_rate:.1f}%")
    
    print(f"\nFrames NOT ending with FF:")
    print(f"  ✅ Successful: {non_ff_successful}")
    print(f"  ❌ Failed:     {non_ff_failed}")
    print(f"  📊 Total:      {non_ff_successful + non_ff_failed}")
    
    if non_ff_successful + non_ff_failed > 0:
        non_ff_success_rate = non_ff_successful / (non_ff_successful + non_ff_failed) * 100
        print(f"  📈 Success rate: {non_ff_success_rate:.1f}%")
    
    print(f"\n🎯 VERDICT:")
    print("-" * 10)
    
    total_successful = ff_successful + non_ff_successful
    total_frames = ff_successful + ff_failed + non_ff_successful + non_ff_failed
    
    if ff_successful > 0 and non_ff_successful > 0:
        print(f"💡 BOTH FF and non-FF frames can be successfully decrypted!")
        print(f"   → FF is NOT an abort indicator - it's part of valid frames")
    elif ff_successful > 0 and non_ff_successful == 0:
        print(f"💡 Only FF frames decrypt successfully")
        print(f"   → Non-FF frames might be incomplete or corrupted")
    elif ff_successful == 0 and non_ff_successful > 0:
        print(f"💡 Only non-FF frames decrypt successfully")
        print(f"   → FF appears to be an abort/error indicator")
    else:
        print(f"💡 No frames decrypt successfully - method issue")
    
    if total_frames > 0:
        overall_success_rate = total_successful / total_frames * 100
        print(f"\n📈 Overall success rate: {total_successful}/{total_frames} = {overall_success_rate:.1f}%")

if __name__ == "__main__":
    main()