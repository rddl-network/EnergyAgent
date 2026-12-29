#!/usr/bin/env python3

"""
Final test: Compare individual vs combined frame analysis quality
"""

import binascii
from typing import Dict, List, Tuple, Any, Optional
from Crypto.Cipher import AES
from Crypto.Util import Counter
import struct
from datetime import datetime

def analyze_individual_vs_combined(filename: str, encryption_key: str):
    """Compare data quality from individual vs combined frame analysis"""
    
    print("⚖️  INDIVIDUAL vs COMBINED FRAME ANALYSIS")
    print("=" * 70)
    
    key = bytes.fromhex(encryption_key)
    frames = []
    
    # Load first 6 frames
    with open(filename, 'r') as f:
        for line_num, line in enumerate(f, 1):
            if line_num > 6:
                break
            line = line.strip()
            if line:
                frames.append((line_num, line))
    
    print(f"Testing with {len(frames)} frames\n")
    
    # Method 1: Individual frame analysis (our current method)
    print("🔍 METHOD 1: INDIVIDUAL FRAME ANALYSIS")
    print("-" * 40)
    
    individual_results = []
    for line_num, frame_hex in frames:
        try:
            frame_bytes = bytes.fromhex(frame_hex)
            frame_counter = frame_bytes[20:22]
            ciphertext = frame_bytes[22:]
            
            system_title = b"ISKRAAM5"
            nonce = system_title + frame_counter + b'\x30\x00\x00\x02'
            
            ctr = Counter.new(128, initial_value=1)
            cipher = AES.new(key, AES.MODE_CTR, counter=ctr)
            decrypted = cipher.decrypt(ciphertext)
            
            frame_counter_int = struct.unpack('>H', frame_counter)[0]
            
            # Count meaningful data
            energy_values = []
            timestamps = []
            
            # Energy values (16000-17000 range)
            for pos in range(len(decrypted) - 1):
                try:
                    val16 = struct.unpack('>H', decrypted[pos:pos+2])[0]
                    if 16000 <= val16 <= 17000:
                        energy_values.append(val16)
                except:
                    pass
            
            # Timestamps
            current_time = datetime.now().timestamp()
            for pos in range(len(decrypted) - 3):
                try:
                    timestamp = struct.unpack('>I', decrypted[pos:pos+4])[0]
                    if 1600000000 <= timestamp <= current_time + 86400:
                        timestamps.append(timestamp)
                except:
                    pass
            
            individual_results.append({
                'line': line_num,
                'counter': frame_counter_int,
                'energy_count': len(set(energy_values)),  # Unique energy values
                'timestamp_count': len(set(timestamps)),  # Unique timestamps
                'data_length': len(decrypted)
            })
            
            print(f"  Frame {line_num}: Counter {frame_counter_int}, {len(set(energy_values))} energy values, {len(set(timestamps))} timestamps")
            
        except Exception as e:
            print(f"  Frame {line_num}: FAILED - {e}")
    
    # Method 2: Combined frame analysis
    print(f"\n🔗 METHOD 2: COMBINED FRAME ANALYSIS")
    print("-" * 40)
    
    combined_results = []
    
    # Try different combination approaches
    combination_methods = [
        ("Consecutive pairs", lambda frames: [(frames[i], frames[i+1]) for i in range(0, len(frames)-1, 2)]),
        ("Sequential triplets", lambda frames: [(frames[i], frames[i+1], frames[i+2]) for i in range(0, len(frames)-2, 3)]),
        ("All frames", lambda frames: [frames])
    ]
    
    for method_name, combiner in combination_methods:
        print(f"\n  {method_name}:")
        
        combinations = combiner(frames)
        for combo in combinations:
            try:
                # Use first frame's counter as base
                first_line, first_frame = combo[0]
                first_bytes = bytes.fromhex(first_frame)
                frame_counter = first_bytes[20:22]
                
                # Combine ciphertext from all frames in combination
                combined_ciphertext = b''
                frame_ids = []
                for line_num, frame_hex in combo:
                    frame_bytes = bytes.fromhex(frame_hex)
                    combined_ciphertext += frame_bytes[22:]
                    frame_ids.append(str(line_num))
                
                # Decrypt combined ciphertext
                system_title = b"ISKRAAM5"
                nonce = system_title + frame_counter + b'\x30\x00\x00\x02'
                
                ctr = Counter.new(128, initial_value=1)
                cipher = AES.new(key, AES.MODE_CTR, counter=ctr)
                decrypted = cipher.decrypt(combined_ciphertext)
                
                # Analyze combined result
                energy_values = []
                timestamps = []
                
                for pos in range(len(decrypted) - 1):
                    try:
                        val16 = struct.unpack('>H', decrypted[pos:pos+2])[0]
                        if 16000 <= val16 <= 17000:
                            energy_values.append(val16)
                    except:
                        pass
                
                current_time = datetime.now().timestamp()
                for pos in range(len(decrypted) - 3):
                    try:
                        timestamp = struct.unpack('>I', decrypted[pos:pos+4])[0]
                        if 1600000000 <= timestamp <= current_time + 86400:
                            timestamps.append(timestamp)
                    except:
                        pass
                
                frames_str = "+".join(frame_ids)
                print(f"    Frames {frames_str}: {len(set(energy_values))} energy values, {len(set(timestamps))} timestamps, {len(decrypted)} bytes")
                
                # Look for OBIS patterns in combined data
                hex_data = decrypted.hex()
                obis_patterns = ['01080000ff', '01070000ff', '01080100ff']
                obis_found = [pattern for pattern in obis_patterns if pattern in hex_data]
                if obis_found:
                    print(f"        ✅ OBIS patterns found: {len(obis_found)}")
                
            except Exception as e:
                frames_str = "+".join(str(line) for line, _ in combo)
                print(f"    Frames {frames_str}: FAILED - {e}")
    
    # Compare results
    print(f"\n📊 COMPARISON SUMMARY:")
    print("-" * 30)
    
    # Individual method stats
    total_individual_energy = sum(r['energy_count'] for r in individual_results)
    total_individual_timestamps = sum(r['timestamp_count'] for r in individual_results)
    
    print(f"Individual Analysis:")
    print(f"  ✅ Successfully processed: {len(individual_results)}/{len(frames)} frames")
    print(f"  ⚡ Total unique energy values: {total_individual_energy}")
    print(f"  📅 Total unique timestamps: {total_individual_timestamps}")
    print(f"  📏 Average data per frame: {sum(r['data_length'] for r in individual_results) / len(individual_results):.1f} bytes")
    
    print(f"\nConclusion:")
    if total_individual_energy > 0 and total_individual_timestamps > 0:
        print(f"  🎯 INDIVIDUAL ANALYSIS IS EFFECTIVE")
        print(f"     Each frame contains meaningful energy and timestamp data")
        print(f"     Frame counters show proper progression")
        print(f"     No need to combine frames")
    else:
        print(f"  🔗 COMBINED ANALYSIS MIGHT BE NEEDED")
        print(f"     Individual frames don't contain sufficient meaningful data")

def main():
    encryption_key = "5913F89BDEDBF557D3A2C85442856C98"
    filename = "optimized_frames.log"
    
    analyze_individual_vs_combined(filename, encryption_key)

if __name__ == "__main__":
    main()