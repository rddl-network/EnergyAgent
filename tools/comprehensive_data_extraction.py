#!/usr/bin/env python3
"""
Complete frame analysis - parse all frames and extract energy data and timestamps
"""

import binascii
from Crypto.Cipher import AES
from Crypto.Util import Counter
import struct
from datetime import datetime

def decrypt_frame(frame_hex, encryption_key):
    """Decrypt frame using the working 2-byte frame counter method"""
    try:
        frame_bytes = bytes.fromhex(frame_hex.replace(' ', ''))
        if len(frame_bytes) < 23:
            return None
            
        key = bytes.fromhex(encryption_key)
        frame_counter = frame_bytes[20:22]  # 2-byte frame counter
        ciphertext = frame_bytes[22:]  # Encrypted data
        
        # Construct nonce (working method)
        system_title = b"ISKRAAM5"
        nonce = system_title + frame_counter + b'\x00\x00' + bytes([0x30]) + b'\x00\x00\x02'
        
        # Decrypt
        ctr = Counter.new(128, initial_value=1)
        cipher = AES.new(key, AES.MODE_CTR, counter=ctr)
        decrypted = cipher.decrypt(ciphertext)
        
        return {
            'frame_counter': struct.unpack('>H', frame_counter)[0],
            'decrypted': decrypted,
            'success': True
        }
        
    except Exception as e:
        return {'success': False, 'error': str(e)}

def find_energy_values(data):
    """Find energy values in decrypted data"""
    energy_values = []
    
    # Look for OBIS 1.8.0 pattern and nearby values
    obis_pattern = b'\x01\x08\x00'
    obis_positions = []
    
    # Find all OBIS 1.8.0 occurrences
    pos = 0
    while pos < len(data) - 2:
        pos = data.find(obis_pattern, pos)
        if pos == -1:
            break
        obis_positions.append(pos)
        pos += 1
    
    # Look for energy values near OBIS codes and throughout the frame
    for i in range(len(data) - 7):
        try:
            # Try 16-bit big-endian
            val16 = struct.unpack('>H', data[i:i+2])[0]
            if 15000 <= val16 <= 18000:  # Reasonable kWh range
                energy_values.append({
                    'value': val16,
                    'position': i,
                    'type': '16-bit',
                    'kwh': val16,
                    'bytes': data[i:i+2].hex(),
                    'near_obis': any(abs(i - obis_pos) < 20 for obis_pos in obis_positions)
                })
            
            # Try 32-bit big-endian
            if i <= len(data) - 4:
                val32 = struct.unpack('>I', data[i:i+4])[0]
                if 15000 <= val32 <= 18000:  # Reasonable kWh range
                    energy_values.append({
                        'value': val32,
                        'position': i,
                        'type': '32-bit',
                        'kwh': val32,
                        'bytes': data[i:i+4].hex(),
                        'near_obis': any(abs(i - obis_pos) < 20 for obis_pos in obis_positions)
                    })
                    
        except:
            continue
    
    return energy_values, obis_positions

def find_timestamps(data):
    """Find Unix timestamps in decrypted data"""
    timestamps = []
    
    for i in range(len(data) - 3):
        try:
            # Try 32-bit big-endian timestamp
            timestamp = struct.unpack('>I', data[i:i+4])[0]
            # Check if it's a reasonable timestamp (2020-2030)
            if 1577836800 < timestamp < 1893456000:  # Jan 1 2020 to Jan 1 2030
                dt = datetime.fromtimestamp(timestamp)
                timestamps.append({
                    'timestamp': timestamp,
                    'position': i,
                    'datetime': dt,
                    'formatted': dt.strftime('%Y-%m-%d %H:%M:%S'),
                    'bytes': data[i:i+4].hex()
                })
        except:
            continue
    
    # Remove duplicates (same timestamp value)
    seen_timestamps = set()
    unique_timestamps = []
    for ts in timestamps:
        if ts['timestamp'] not in seen_timestamps:
            seen_timestamps.add(ts['timestamp'])
            unique_timestamps.append(ts)
    
    # Sort by timestamp
    unique_timestamps.sort(key=lambda x: x['timestamp'])
    
    return unique_timestamps

def main():
    print("📊 COMPLETE FRAME ANALYSIS - ALL DATA AND TIMESTAMPS")
    print("=" * 65)
    
    encryption_key = '5913F89BDEDBF557D3A2C85442856C98'
    
    # Read all frames
    with open('../optimized_frames.log', 'r') as f:
        all_frames = [line.strip() for line in f if line.strip()]
    
    print(f"🔍 Analyzing {len(all_frames)} frames...\n")
    
    all_energy_values = []
    all_timestamps = []
    successful_frames = 0
    
    # Process each frame
    for frame_num, frame_hex in enumerate(all_frames, 1):
        ends_with_ff = frame_hex.strip().endswith('ff')
        
        # Decrypt frame
        result = decrypt_frame(frame_hex, encryption_key)
        
        if not result or not result['success']:
            print(f"❌ Frame {frame_num:3d}: Decryption failed")
            continue
        
        successful_frames += 1
        
        # Find energy values and timestamps
        energy_values, obis_positions = find_energy_values(result['decrypted'])
        timestamps = find_timestamps(result['decrypted'])
        
        # Store for summary
        for ev in energy_values:
            ev['frame_num'] = frame_num
            ev['frame_counter'] = result['frame_counter']
            all_energy_values.append(ev)
        
        for ts in timestamps:
            ts['frame_num'] = frame_num
            ts['frame_counter'] = result['frame_counter']
            all_timestamps.append(ts)
        
        # Print frame summary
        ff_indicator = "FF" if ends_with_ff else "  "
        energy_count = len(energy_values)
        timestamp_count = len(timestamps)
        obis_count = len(obis_positions)
        
        status_line = f"✅ Frame {frame_num:3d} [{ff_indicator}] | Counter: {result['frame_counter']:5d} | "
        status_line += f"Energy: {energy_count:2d} | Timestamps: {timestamp_count:2d} | OBIS: {obis_count}"
        print(status_line)
        
        # Print energy values for this frame
        if energy_values:
            for ev in energy_values:
                obis_marker = "🎯" if ev['near_obis'] else "  "
                print(f"     {obis_marker} Energy: {ev['kwh']:5d} kWh | Pos: {ev['position']:3d} | {ev['type']} | {ev['bytes']}")
        
        # Print timestamps for this frame
        if timestamps:
            for ts in timestamps:
                print(f"       ⏰ Time: {ts['formatted']} | Pos: {ts['position']:3d} | {ts['bytes']}")
        
        if energy_values or timestamps:
            print()  # Empty line after frames with data
    
    print("\n" + "=" * 65)
    print("📈 SUMMARY STATISTICS")
    print("=" * 65)
    
    print(f"✅ Successfully decrypted: {successful_frames}/{len(all_frames)} frames ({successful_frames/len(all_frames)*100:.1f}%)")
    print(f"🔋 Total energy values found: {len(all_energy_values)}")
    print(f"⏰ Total timestamps found: {len(all_timestamps)}")
    
    # Energy value statistics
    if all_energy_values:
        print(f"\n🔋 ENERGY VALUES SUMMARY:")
        print("-" * 30)
        
        # Sort by energy value
        sorted_energy = sorted(all_energy_values, key=lambda x: x['kwh'])
        
        print(f"📊 Range: {sorted_energy[0]['kwh']} - {sorted_energy[-1]['kwh']} kWh")
        print(f"📊 Unique values: {len(set(ev['kwh'] for ev in all_energy_values))}")
        
        # Show distribution
        energy_counts = {}
        for ev in all_energy_values:
            kwh = ev['kwh']
            if kwh not in energy_counts:
                energy_counts[kwh] = []
            energy_counts[kwh].append(ev['frame_num'])
        
        print(f"\n🔢 ENERGY VALUE DISTRIBUTION (showing first 10):")
        for i, (kwh, frames) in enumerate(sorted(energy_counts.items())):
            if i >= 10:
                break
            frame_list = ', '.join(map(str, frames[:5]))  # Show first 5 frames
            if len(frames) > 5:
                frame_list += f", ... (+{len(frames)-5} more)"
            print(f"   {kwh:5d} kWh: frames {frame_list}")
    
    # Timestamp statistics
    if all_timestamps:
        print(f"\n⏰ TIMESTAMP SUMMARY:")
        print("-" * 25)
        
        # Remove duplicates and sort
        unique_timestamps = {}
        for ts in all_timestamps:
            if ts['timestamp'] not in unique_timestamps:
                unique_timestamps[ts['timestamp']] = ts
        
        sorted_timestamps = sorted(unique_timestamps.values(), key=lambda x: x['timestamp'])
        
        print(f"📊 Unique timestamps: {len(sorted_timestamps)}")
        print(f"📊 Time range: {sorted_timestamps[0]['formatted']} to {sorted_timestamps[-1]['formatted']}")
        
        print(f"\n📅 TIMESTAMP CHRONOLOGY (showing first 10):")
        for i, ts in enumerate(sorted_timestamps):
            if i >= 10:
                break
            print(f"   {ts['formatted']} | Frame {ts['frame_num']:3d}")
    
    print(f"\n✅ Analysis complete!")

if __name__ == "__main__":
    main()