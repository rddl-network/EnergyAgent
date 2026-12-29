#!/usr/bin/env python3

"""
Complete frame analysis for all frames in optimized_frames.log
Includes timestamp extraction and comprehensive energy value tracking
"""

import binascii
from typing import Dict, List, Tuple, Any, Optional
from Crypto.Cipher import AES
from Crypto.Util import Counter
import struct
from datetime import datetime, timezone

def parse_dlms_timestamp(data: bytes, pos: int) -> Optional[Dict]:
    """Parse DLMS timestamp format (12 bytes: YYYY MM DD WW HH MM SS HH deviation status)"""
    if pos + 12 > len(data):
        return None
        
    try:
        # DLMS timestamp format: Year(2) Month(1) Day(1) DayOfWeek(1) Hour(1) Minute(1) Second(1) Hundredths(1) Deviation(2) Status(1)
        year = struct.unpack('>H', data[pos:pos+2])[0]
        month = data[pos+2]
        day = data[pos+3]
        day_of_week = data[pos+4]
        hour = data[pos+5]
        minute = data[pos+6]
        second = data[pos+7]
        hundredths = data[pos+8]
        deviation = struct.unpack('>h', data[pos+9:pos+11])[0]  # signed 16-bit
        status = data[pos+11]
        
        # Validate ranges
        if (1900 <= year <= 2100 and 1 <= month <= 12 and 1 <= day <= 31 and 
            0 <= hour <= 23 and 0 <= minute <= 59 and 0 <= second <= 59):
            
            return {
                'year': year,
                'month': month,
                'day': day,
                'day_of_week': day_of_week,
                'hour': hour,
                'minute': minute,
                'second': second,
                'hundredths': hundredths,
                'deviation_minutes': deviation,
                'status': status,
                'datetime_str': f"{year:04d}-{month:02d}-{day:02d} {hour:02d}:{minute:02d}:{second:02d}.{hundredths:02d}",
                'raw_bytes': data[pos:pos+12].hex()
            }
    except:
        pass
    
    return None

def search_for_timestamps(data: bytes) -> List[Dict]:
    """Search for potential timestamps in decrypted data"""
    timestamps = []
    
    # Look for DLMS timestamp patterns
    for i in range(len(data) - 11):
        # Check for potential year values (2020-2030 range)
        if i + 1 < len(data):
            try:
                year = struct.unpack('>H', data[i:i+2])[0]
                if 2020 <= year <= 2030:
                    timestamp = parse_dlms_timestamp(data, i)
                    if timestamp:
                        timestamps.append({
                            'position': i,
                            'type': 'DLMS_TIMESTAMP',
                            **timestamp
                        })
            except:
                pass
    
    # Look for Unix timestamp patterns (32-bit)
    current_time = datetime.now().timestamp()
    for i in range(len(data) - 3):
        try:
            # Big-endian 32-bit timestamp
            timestamp = struct.unpack('>I', data[i:i+4])[0]
            if 1600000000 <= timestamp <= current_time + 86400:  # Reasonable range
                dt = datetime.fromtimestamp(timestamp)
                timestamps.append({
                    'position': i,
                    'type': 'UNIX_TIMESTAMP_BE',
                    'timestamp': timestamp,
                    'datetime_str': dt.strftime('%Y-%m-%d %H:%M:%S'),
                    'raw_bytes': data[i:i+4].hex()
                })
                
            # Little-endian 32-bit timestamp
            timestamp = struct.unpack('<I', data[i:i+4])[0]
            if 1600000000 <= timestamp <= current_time + 86400:
                dt = datetime.fromtimestamp(timestamp)
                timestamps.append({
                    'position': i,
                    'type': 'UNIX_TIMESTAMP_LE',
                    'timestamp': timestamp,
                    'datetime_str': dt.strftime('%Y-%m-%d %H:%M:%S'),
                    'raw_bytes': data[i:i+4].hex()
                })
        except:
            pass
    
    return timestamps

def find_energy_values(data: bytes, target_range=(16000, 17000)) -> List[Dict]:
    """Find potential energy values in the data"""
    values = []
    
    # 16-bit values
    for i in range(len(data) - 1):
        try:
            # Big-endian 16-bit
            value = struct.unpack('>H', data[i:i+2])[0]
            if target_range[0] <= value <= target_range[1]:
                values.append({
                    'position': i,
                    'value': value,
                    'encoding': 'uint16_be',
                    'raw_bytes': data[i:i+2].hex(),
                    'likely_energy': True
                })
                
            # Little-endian 16-bit
            value = struct.unpack('<H', data[i:i+2])[0]
            if target_range[0] <= value <= target_range[1]:
                values.append({
                    'position': i,
                    'value': value,
                    'encoding': 'uint16_le',
                    'raw_bytes': data[i:i+2].hex(),
                    'likely_energy': True
                })
        except:
            pass
    
    # 32-bit values (potentially scaled)
    for i in range(len(data) - 3):
        try:
            # Big-endian 32-bit
            raw_value = struct.unpack('>I', data[i:i+4])[0]
            for scale in [1, 10, 100, 1000, 10000]:
                scaled_value = raw_value / scale
                if target_range[0] <= scaled_value <= target_range[1]:
                    values.append({
                        'position': i,
                        'raw_value': raw_value,
                        'value': scaled_value,
                        'scale': scale,
                        'encoding': f'uint32_be_scale{scale}',
                        'raw_bytes': data[i:i+4].hex(),
                        'likely_energy': scale >= 100
                    })
                    break
        except:
            pass
    
    return values

def decrypt_frame(frame_hex: str, encryption_key: str) -> Optional[Dict]:
    """Decrypt a single frame using the working approach"""
    try:
        frame_hex_clean = frame_hex.replace(' ', '')
        frame_bytes = bytes.fromhex(frame_hex_clean)
        
        if len(frame_bytes) < 20:
            return None
            
        key = bytes.fromhex(encryption_key)
        
        # Use the working approach: frame counter at position 12-15
        frame_counter = frame_bytes[12:16]
        security_control = frame_bytes[16]
        ciphertext = frame_bytes[19:-1]
        
        # Construct nonce using ISKRAAM5 system title
        system_title = b"ISKRAAM5"
        nonce = system_title + frame_counter + bytes([security_control]) + b'\x00\x00\x02'
        
        # Decrypt using AES-CTR with 128-bit counter starting at 1
        ctr = Counter.new(128, initial_value=1)
        cipher = AES.new(key, AES.MODE_CTR, counter=ctr)
        decrypted = cipher.decrypt(ciphertext)
        
        return {
            'frame_hex': frame_hex_clean,
            'frame_length': len(frame_bytes),
            'frame_counter': frame_counter.hex(),
            'frame_counter_int': struct.unpack('>I', frame_counter)[0],
            'security_control': security_control,
            'decrypted': decrypted,
            'decrypted_hex': decrypted.hex(),
            'nonce': nonce.hex()
        }
        
    except Exception as e:
        return None

def analyze_all_frames(filename: str, encryption_key: str) -> Dict:
    """Analyze all frames in the log file"""
    
    print(f"🔍 ANALYZING ALL FRAMES FROM {filename}")
    print("=" * 80)
    
    results = {
        'total_frames': 0,
        'successful_decryptions': 0,
        'frames': [],
        'all_timestamps': [],
        'all_energy_values': [],
        'frame_counter_sequence': [],
        'summary': {
            'energy_value_progression': [],
            'timestamp_progression': [],
            'frame_counter_gaps': []
        }
    }
    
    with open(filename, 'r') as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
                
            results['total_frames'] += 1
            
            # Decrypt frame
            decryption_result = decrypt_frame(line, encryption_key)
            
            if decryption_result:
                results['successful_decryptions'] += 1
                
                # Search for timestamps
                timestamps = search_for_timestamps(decryption_result['decrypted'])
                
                # Search for energy values
                energy_values = find_energy_values(decryption_result['decrypted'])
                
                frame_data = {
                    'line_number': line_num,
                    'frame_counter_int': decryption_result['frame_counter_int'],
                    'frame_counter_hex': decryption_result['frame_counter'],
                    'decrypted_length': len(decryption_result['decrypted']),
                    'timestamps': timestamps,
                    'energy_values': energy_values,
                    'decrypted_hex': decryption_result['decrypted_hex']
                }
                
                results['frames'].append(frame_data)
                results['frame_counter_sequence'].append(decryption_result['frame_counter_int'])
                
                # Collect all timestamps and energy values
                for ts in timestamps:
                    ts['frame_line'] = line_num
                    ts['frame_counter'] = decryption_result['frame_counter_int']
                    results['all_timestamps'].append(ts)
                
                for ev in energy_values:
                    ev['frame_line'] = line_num
                    ev['frame_counter'] = decryption_result['frame_counter_int']
                    results['all_energy_values'].append(ev)
                
                # Print frame summary
                print(f"\n📋 FRAME {line_num} (Counter: {decryption_result['frame_counter_int']})")
                print(f"   Decrypted: {len(decryption_result['decrypted'])} bytes")
                
                if timestamps:
                    print(f"   ⏰ TIMESTAMPS FOUND ({len(timestamps)}):")
                    for ts in timestamps:
                        print(f"      • {ts['datetime_str']} ({ts['type']}) at pos {ts['position']}")
                
                if energy_values:
                    print(f"   ⚡ ENERGY VALUES ({len(energy_values)}):")
                    for ev in energy_values[:3]:  # Show first 3
                        if 'scale' in ev:
                            print(f"      • {ev['value']:.3f} kWh (raw: {ev['raw_value']}, scale: 1/{ev['scale']}) at pos {ev['position']}")
                        else:
                            print(f"      • {ev['value']} at pos {ev['position']} ({ev['encoding']})")
                
            else:
                print(f"\n❌ FRAME {line_num}: Decryption failed")
    
    # Analyze progressions
    if results['all_energy_values']:
        # Sort by frame counter to see progression
        sorted_energy = sorted(results['all_energy_values'], key=lambda x: x['frame_counter'])
        results['summary']['energy_value_progression'] = [
            {'frame_counter': ev['frame_counter'], 'value': ev['value'], 'frame_line': ev['frame_line']}
            for ev in sorted_energy if ev['likely_energy']
        ]
    
    if results['all_timestamps']:
        sorted_timestamps = sorted(results['all_timestamps'], key=lambda x: x['frame_counter'])
        results['summary']['timestamp_progression'] = [
            {'frame_counter': ts['frame_counter'], 'datetime': ts['datetime_str'], 'frame_line': ts['frame_line']}
            for ts in sorted_timestamps
        ]
    
    # Check for frame counter gaps
    counters = sorted(results['frame_counter_sequence'])
    for i in range(1, len(counters)):
        gap = counters[i] - counters[i-1]
        if gap > 1:
            results['summary']['frame_counter_gaps'].append({
                'from': counters[i-1],
                'to': counters[i],
                'gap': gap
            })
    
    return results

def print_summary(results: Dict) -> None:
    """Print comprehensive analysis summary"""
    
    print(f"\n{'='*80}")
    print(f"📊 COMPREHENSIVE ANALYSIS SUMMARY")
    print(f"{'='*80}")
    
    print(f"📁 Total Frames: {results['total_frames']}")
    print(f"✅ Successful Decryptions: {results['successful_decryptions']}")
    print(f"⏰ Total Timestamps Found: {len(results['all_timestamps'])}")
    print(f"⚡ Total Energy Values Found: {len(results['all_energy_values'])}")
    
    # Frame counter analysis
    if results['frame_counter_sequence']:
        counters = results['frame_counter_sequence']
        print(f"\n🔢 Frame Counter Analysis:")
        print(f"   Range: {min(counters)} - {max(counters)}")
        print(f"   Total Range: {max(counters) - min(counters)}")
        
        if results['summary']['frame_counter_gaps']:
            print(f"   Gaps Found: {len(results['summary']['frame_counter_gaps'])}")
            for gap in results['summary']['frame_counter_gaps'][:3]:
                print(f"      • Gap of {gap['gap']} between {gap['from']} and {gap['to']}")
    
    # Timestamp analysis
    if results['all_timestamps']:
        print(f"\n⏰ Timestamp Analysis:")
        timestamp_types = {}
        for ts in results['all_timestamps']:
            timestamp_types[ts['type']] = timestamp_types.get(ts['type'], 0) + 1
        
        for ts_type, count in timestamp_types.items():
            print(f"   {ts_type}: {count} occurrences")
        
        if results['summary']['timestamp_progression']:
            print(f"\n   📅 Timestamp Progression (first 5):")
            for ts in results['summary']['timestamp_progression'][:5]:
                print(f"      • Frame {ts['frame_line']}: {ts['datetime']}")
    
    # Energy value analysis
    if results['all_energy_values']:
        print(f"\n⚡ Energy Value Analysis:")
        
        # Group by likely energy values
        likely_energy = [ev for ev in results['all_energy_values'] if ev.get('likely_energy', False)]
        print(f"   Likely Energy Values: {len(likely_energy)}")
        
        if results['summary']['energy_value_progression']:
            print(f"\n   📈 Energy Value Progression (first 10):")
            for ev in results['summary']['energy_value_progression'][:10]:
                print(f"      • Frame {ev['frame_line']}: {ev['value']:.3f} kWh")
            
            # Check for progression pattern
            values = [ev['value'] for ev in results['summary']['energy_value_progression']]
            if len(values) > 1:
                increasing = all(values[i] <= values[i+1] for i in range(len(values)-1))
                if increasing:
                    print(f"   📊 Pattern: Energy values are increasing (cumulative counter)")
                    total_increase = values[-1] - values[0]
                    print(f"   📊 Total increase: {total_increase:.3f} kWh over {len(values)} readings")

def main():
    encryption_key = "5913F89BDEDBF557D3A2C85442856C98"
    filename = "optimized_frames.log"
    
    # Analyze all frames
    results = analyze_all_frames(filename, encryption_key)
    
    # Print summary
    print_summary(results)
    
    # Save detailed results to file
    print(f"\n💾 Analysis complete! Processed {results['total_frames']} frames with {results['successful_decryptions']} successful decryptions.")

if __name__ == "__main__":
    main()