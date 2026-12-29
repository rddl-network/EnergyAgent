#!/usr/bin/env python3

"""
Check if frames should be combined vs analyzed individually
"""

import binascii
from typing import Dict, List, Tuple, Any, Optional
from Crypto.Cipher import AES
from Crypto.Util import Counter
import struct
from datetime import datetime

def analyze_frame_relationships(filename: str, encryption_key: str):
    """Analyze if frames should be combined or are independent"""
    
    print("🔗 FRAME RELATIONSHIP ANALYSIS")
    print("=" * 60)
    
    frames_data = []
    
    # Load and decrypt first 10 frames
    with open(filename, 'r') as f:
        for line_num, line in enumerate(f, 1):
            if line_num > 10:  # Analyze first 10 frames
                break
                
            line = line.strip()
            if not line:
                continue
                
            try:
                frame_bytes = bytes.fromhex(line)
                if len(frame_bytes) < 23:
                    continue
                    
                key = bytes.fromhex(encryption_key)
                frame_counter = frame_bytes[20:22]
                ciphertext = frame_bytes[22:]
                
                system_title = b"ISKRAAM5"
                nonce = system_title + frame_counter + b'\x30\x00\x00\x02'
                
                ctr = Counter.new(128, initial_value=1)
                cipher = AES.new(key, AES.MODE_CTR, counter=ctr)
                decrypted = cipher.decrypt(ciphertext)
                
                frame_counter_int = struct.unpack('>H', frame_counter)[0]
                
                frames_data.append({
                    'line': line_num,
                    'counter': frame_counter_int,
                    'length': len(frame_bytes),
                    'decrypted_length': len(decrypted),
                    'decrypted': decrypted,
                    'decrypted_hex': decrypted.hex(),
                    'raw_frame': line
                })
                
            except Exception as e:
                print(f"❌ Failed to decrypt frame {line_num}: {e}")
    
    frames_data.sort(key=lambda x: x['counter'])
    
    print(f"\n📊 FRAME CHARACTERISTICS:")
    print("Line | Counter | Length | Decr.Len | First 16 bytes")
    print("-" * 65)
    
    for frame in frames_data:
        first_16 = frame['decrypted_hex'][:32]  # First 16 bytes as hex
        print(f"{frame['line']:4d} | {frame['counter']:7d} | {frame['length']:6d} | {frame['decrypted_length']:8d} | {first_16}")
    
    # Check for segmentation indicators
    print(f"\n🔍 SEGMENTATION ANALYSIS:")
    
    for i, frame in enumerate(frames_data):
        decrypted = frame['decrypted']
        
        # Look for DLMS segmentation indicators
        segmentation_indicators = []
        
        # Check first few bytes for DLMS structure
        if len(decrypted) > 0:
            first_byte = decrypted[0]
            if first_byte in [0xC1, 0xC4, 0xC0]:  # DLMS PDU types
                segmentation_indicators.append(f"DLMS PDU type: 0x{first_byte:02x}")
        
        # Check for continuation/segmentation flags
        if len(decrypted) > 1:
            if decrypted[-1] == 0xFF:
                segmentation_indicators.append("Ends with 0xFF (possible continuation)")
            if decrypted[0] == 0x00 and i > 0:
                segmentation_indicators.append("Starts with 0x00 (possible continuation)")
        
        # Check for partial OBIS codes
        hex_data = frame['decrypted_hex']
        partial_obis = []
        for obis_name, pattern in [('1.8.0', '01080000ff'), ('1.7.0', '01070000ff')]:
            # Check for partial matches at the end
            for partial_len in range(2, len(pattern), 2):
                partial = pattern[:partial_len]
                if hex_data.endswith(partial):
                    partial_obis.append(f"Partial {obis_name}: {partial}")
        
        if segmentation_indicators or partial_obis:
            print(f"  Frame {frame['line']} (Counter {frame['counter']}):")
            for indicator in segmentation_indicators:
                print(f"    🔗 {indicator}")
            for partial in partial_obis:  
                print(f"    🧩 {partial}")
    
    # Try combining consecutive frames
    print(f"\n🔗 TESTING FRAME COMBINATIONS:")
    
    for i in range(len(frames_data) - 1):
        frame1 = frames_data[i]
        frame2 = frames_data[i + 1]
        
        print(f"\n  Combining Frame {frame1['line']} + Frame {frame2['line']}:")
        
        # Method 1: Concatenate decrypted data
        combined_decrypted = frame1['decrypted'] + frame2['decrypted']
        print(f"    Combined length: {len(combined_decrypted)} bytes")
        
        # Look for OBIS patterns in combined data
        combined_hex = combined_decrypted.hex()
        obis_found = []
        for obis_name, pattern in [('1.8.0', '01080000ff'), ('1.7.0', '01070000ff'), ('1.8.1', '01080100ff')]:
            if pattern in combined_hex:
                obis_found.append(obis_name)
        
        if obis_found:
            print(f"    ✅ OBIS codes found in combination: {obis_found}")
        
        # Method 2: Try combining at ciphertext level before decryption
        try:
            combined_ciphertext = bytes.fromhex(frame1['raw_frame'][44:]) + bytes.fromhex(frame2['raw_frame'][44:])
            
            # Use frame1's counter for nonce
            system_title = b"ISKRAAM5"
            frame_counter = struct.pack('>H', frame1['counter'])
            nonce = system_title + frame_counter + b'\x30\x00\x00\x02'
            
            ctr = Counter.new(128, initial_value=1)
            cipher = AES.new(bytes.fromhex(encryption_key), AES.MODE_CTR, counter=ctr)
            combined_decrypted_alt = cipher.decrypt(combined_ciphertext)
            
            combined_hex_alt = combined_decrypted_alt.hex()
            obis_found_alt = []
            for obis_name, pattern in [('1.8.0', '01080000ff'), ('1.7.0', '01070000ff')]:
                if pattern in combined_hex_alt:
                    obis_found_alt.append(obis_name)
            
            if obis_found_alt:
                print(f"    ✅ OBIS codes in ciphertext combination: {obis_found_alt}")
            
        except Exception as e:
            print(f"    ❌ Ciphertext combination failed: {e}")
    
    # Conclusion
    print(f"\n🎯 ANALYSIS CONCLUSION:")
    
    # Check if frames look complete individually
    complete_frames = 0
    for frame in frames_data:
        # Look for complete DLMS structure indicators
        decrypted = frame['decrypted']
        if len(decrypted) > 2:
            # Check for proper DLMS start
            if decrypted[0] in [0xC1, 0xC4, 0xC0]:
                complete_frames += 1
    
    print(f"  Frames with DLMS PDU headers: {complete_frames}/{len(frames_data)}")
    
    if complete_frames > len(frames_data) * 0.5:
        print(f"  ✅ RECOMMENDATION: Analyze frames INDIVIDUALLY")
        print(f"     Each frame appears to be a complete DLMS response")
    else:
        print(f"  🔗 RECOMMENDATION: Try COMBINING frames")
        print(f"     Frames may be segmented parts of larger responses")

def main():
    encryption_key = "5913F89BDEDBF557D3A2C85442856C98"
    filename = "optimized_frames.log"
    
    analyze_frame_relationships(filename, encryption_key)

if __name__ == "__main__":
    main()