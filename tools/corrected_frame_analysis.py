#!/usr/bin/env python3

"""
Corrected frame analysis using the actual HDLC structure with 2-byte frame counter
"""

import binascii
from typing import Dict, List, Tuple, Any, Optional
from Crypto.Cipher import AES
from Crypto.Util import Counter
import struct
from datetime import datetime

def parse_frame_correctly(frame_hex: str, encryption_key: str) -> Optional[Dict]:
    """Parse frame using the correct HDLC structure"""
    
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
                    'nonce_length': len(nonce)
                }
            except Exception as e:
                continue
                
        return None
        
    except Exception as e:
        return None

def find_energy_values_and_timestamps(decrypted_data: bytes) -> Dict:
    """Find energy values and timestamps in decrypted data"""
    
    results = {
        'energy_values': [],
        'timestamps': [],
        'obis_codes': []
    }
    
    # Look for energy values (16000-17000 range)
    for pos in range(len(decrypted_data) - 7):
        # Try different encodings
        try:
            # 16-bit big-endian
            val16_be = struct.unpack('>H', decrypted_data[pos:pos+2])[0]
            if 16000 <= val16_be <= 17000:
                results['energy_values'].append({
                    'value': val16_be,
                    'position': pos,
                    'encoding': '16-bit BE',
                    'bytes': decrypted_data[pos:pos+2].hex()
                })
            
            # 32-bit big-endian
            val32_be = struct.unpack('>I', decrypted_data[pos:pos+4])[0]
            if 16000 <= val32_be <= 17000:
                results['energy_values'].append({
                    'value': val32_be,
                    'position': pos,
                    'encoding': '32-bit BE',
                    'bytes': decrypted_data[pos:pos+4].hex()
                })
                
            # 32-bit little-endian
            val32_le = struct.unpack('<I', decrypted_data[pos:pos+4])[0]
            if 16000 <= val32_le <= 17000:
                results['energy_values'].append({
                    'value': val32_le,
                    'position': pos,
                    'encoding': '32-bit LE',
                    'bytes': decrypted_data[pos:pos+4].hex()
                })
        except:
            pass
    
    # Look for Unix timestamps
    current_time = datetime.now().timestamp()
    for pos in range(len(decrypted_data) - 3):
        try:
            # 32-bit big-endian timestamp
            timestamp = struct.unpack('>I', decrypted_data[pos:pos+4])[0]
            if 1600000000 <= timestamp <= current_time + 86400:
                dt = datetime.fromtimestamp(timestamp)
                results['timestamps'].append({
                    'timestamp': timestamp,
                    'datetime': dt.strftime('%Y-%m-%d %H:%M:%S'),
                    'position': pos,
                    'encoding': '32-bit BE',
                    'bytes': decrypted_data[pos:pos+4].hex()
                })
                
            # 32-bit little-endian timestamp
            timestamp_le = struct.unpack('<I', decrypted_data[pos:pos+4])[0]
            if 1600000000 <= timestamp_le <= current_time + 86400:
                dt = datetime.fromtimestamp(timestamp_le)
                results['timestamps'].append({
                    'timestamp': timestamp_le,
                    'datetime': dt.strftime('%Y-%m-%d %H:%M:%S'),
                    'position': pos,
                    'encoding': '32-bit LE',
                    'bytes': decrypted_data[pos:pos+4].hex()
                })
        except:
            pass
    
    # Look for OBIS codes (1.8.0 = 01 08 00 FF)
    obis_patterns = {
        '1.8.0': '01080000ff',
        '1.7.0': '01070000ff',
        '1.8.1': '01080100ff',
        '1.8.2': '01080200ff',
    }
    
    hex_data = decrypted_data.hex()
    for obis_name, pattern in obis_patterns.items():
        pos = hex_data.find(pattern)
        if pos >= 0:
            results['obis_codes'].append({
                'obis': obis_name,
                'pattern': pattern,
                'position': pos // 2,
                'hex_pos': pos
            })
    
    return results

def analyze_all_frames_correctly(filename: str, encryption_key: str):
    """Analyze all frames with the correct structure"""
    
    print("🎯 CORRECTED FRAME ANALYSIS - 2-BYTE FRAME COUNTER")
    print("=" * 70)
    
    successful_frames = []
    failed_frames = []
    
    with open(filename, 'r') as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
                
            result = parse_frame_correctly(line, encryption_key)
            if result:
                result['line_number'] = line_num
                result['raw_frame'] = line
                
                # Analyze decrypted content
                analysis = find_energy_values_and_timestamps(result['decrypted'])
                result.update(analysis)
                
                successful_frames.append(result)
            else:
                failed_frames.append(line_num)
    
    print(f"✅ Successfully decrypted: {len(successful_frames)}/{len(successful_frames) + len(failed_frames)} frames")
    
    if failed_frames:
        print(f"❌ Failed frames: {failed_frames[:10]}")
    
    # Sort frames by frame counter to see progression
    successful_frames.sort(key=lambda x: x['frame_counter_int'])
    
    print(f"\n🔢 FRAME COUNTER PROGRESSION:")
    print("Line | Counter | Energy Values | Timestamps")
    print("-" * 60)
    
    for frame in successful_frames[:20]:  # Show first 20
        energy_str = f"{len(frame['energy_values'])} values"
        if frame['energy_values']:
            sample_value = frame['energy_values'][0]['value']
            energy_str = f"{len(frame['energy_values'])} values (e.g., {sample_value})"
        
        timestamp_str = f"{len(frame['timestamps'])} timestamps"
        if frame['timestamps']:
            sample_ts = frame['timestamps'][0]['datetime']
            timestamp_str = f"{len(frame['timestamps'])} ts (e.g., {sample_ts})"
        
        print(f"{frame['line_number']:4d} | {frame['frame_counter_int']:7d} | {energy_str:20s} | {timestamp_str}")
    
    if len(successful_frames) > 20:
        print(f"... ({len(successful_frames) - 20} more frames)")
        last_frame = successful_frames[-1]
        energy_str = f"{len(last_frame['energy_values'])} values"
        if last_frame['energy_values']:
            sample_value = last_frame['energy_values'][0]['value']
            energy_str = f"{len(last_frame['energy_values'])} values (e.g., {sample_value})"
        print(f"{last_frame['line_number']:4d} | {last_frame['frame_counter_int']:7d} | {energy_str:20s} | {len(last_frame['timestamps'])} timestamps")
    
    # Check for incremental progression
    if len(successful_frames) > 1:
        counter_diffs = []
        for i in range(len(successful_frames) - 1):
            diff = successful_frames[i+1]['frame_counter_int'] - successful_frames[i]['frame_counter_int']
            counter_diffs.append(diff)
        
        print(f"\n📈 FRAME COUNTER INCREMENTS:")
        print(f"   First 10 increments: {counter_diffs[:10]}")
        print(f"   Positive increments: {sum(1 for d in counter_diffs if d > 0)}/{len(counter_diffs)}")
        print(f"   Average increment: {sum(counter_diffs) / len(counter_diffs):.1f}")
    
    # Analyze energy value progression
    frames_with_energy = [f for f in successful_frames if f['energy_values']]
    if len(frames_with_energy) > 1:
        print(f"\n⚡ ENERGY VALUE PROGRESSION:")
        print("Counter | Energy Value | Change")
        print("-" * 35)
        
        prev_energy = None
        for frame in frames_with_energy[:15]:
            energy_val = frame['energy_values'][0]['value']  # Take first energy value
            change_str = ""
            if prev_energy is not None:
                change = energy_val - prev_energy
                change_str = f"({change:+d})"
            
            print(f"{frame['frame_counter_int']:7d} | {energy_val:11d} | {change_str}")
            prev_energy = energy_val
    
    return successful_frames

def main():
    encryption_key = "5913F89BDEDBF557D3A2C85442856C98"
    filename = "optimized_frames.log"
    
    successful_frames = analyze_all_frames_correctly(filename, encryption_key)
    
    # Summary statistics
    total_energy_values = sum(len(f['energy_values']) for f in successful_frames)
    total_timestamps = sum(len(f['timestamps']) for f in successful_frames)
    
    print(f"\n📊 SUMMARY:")
    print(f"   Total frames processed: {len(successful_frames)}")
    print(f"   Total energy values found: {total_energy_values}")
    print(f"   Total timestamps found: {total_timestamps}")
    print(f"   Frame counter range: {successful_frames[0]['frame_counter_int']} - {successful_frames[-1]['frame_counter_int']}")

if __name__ == "__main__":
    main()