#!/usr/bin/env python3
"""
Filter out frames ending with FF (abort indicators) and analyze only valid frames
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
        'total_length': len(frame_bytes)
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
    """Analyze COSEM data for OBIS codes and values"""
    results = []
    
    # Look for OBIS code pattern 1.8.0 (0x01, 0x08, 0x00)
    obis_pattern = b'\x01\x08\x00'
    
    i = 0
    while i < len(data) - 10:
        if data[i:i+3] == obis_pattern:
            # Found 1.8.0 OBIS code
            try:
                # Skip to potential value (typically after attribute selector)
                start_pos = i + 3
                
                # Look for value patterns
                for offset in range(1, 20):
                    if start_pos + offset + 8 < len(data):
                        # Try different value interpretations
                        try:
                            # Try as 32-bit big-endian
                            value_32 = struct.unpack('>I', data[start_pos + offset:start_pos + offset + 4])[0]
                            if 10000 < value_32 < 100000:  # Reasonable kWh range
                                results.append({
                                    'obis_pos': i,
                                    'value_pos': start_pos + offset,
                                    'value': value_32,
                                    'type': '32-bit BE',
                                    'kwh_display': value_32 / 1000.0
                                })
                        except:
                            pass
                            
                        try:
                            # Try as 64-bit big-endian
                            value_64 = struct.unpack('>Q', data[start_pos + offset:start_pos + offset + 8])[0]
                            if 10000 < value_64 < 100000:  # Reasonable kWh range
                                results.append({
                                    'obis_pos': i,
                                    'value_pos': start_pos + offset,
                                    'value': value_64,
                                    'type': '64-bit BE',
                                    'kwh_display': value_64 / 1000.0
                                })
                        except:
                            pass
            except:
                pass
        i += 1
    
    return results

def find_timestamps(data):
    """Find Unix timestamps in the data"""
    timestamps = []
    
    for i in range(len(data) - 4):
        try:
            # Try 32-bit big-endian timestamp
            timestamp = struct.unpack('>I', data[i:i+4])[0]
            # Check if it's a reasonable timestamp (2020-2030)
            if 1577836800 < timestamp < 1893456000:  # Jan 1 2020 to Jan 1 2030
                import datetime
                dt = datetime.datetime.fromtimestamp(timestamp)
                timestamps.append({
                    'position': i,
                    'timestamp': timestamp,
                    'datetime': dt.strftime('%Y-%m-%d %H:%M:%S')
                })
        except:
            pass
    
    return timestamps

def main():
    print("🚫 FILTERING OUT ABORT FRAMES (ending with FF)")
    print("=" * 60)
    
    customer_key = bytes.fromhex('5913F89BDEDBF557D3A2C85442856C98')
    
    # Read all frames
    with open('optimized_frames.log', 'r') as f:
        all_frames = [line.strip() for line in f if line.strip()]
    
    # Filter out frames ending with FF
    valid_frames = [frame for frame in all_frames if not frame.endswith('ff')]
    abort_frames = [frame for frame in all_frames if frame.endswith('ff')]
    
    print(f"📊 FRAME STATISTICS:")
    print(f"Total frames: {len(all_frames)}")
    print(f"Abort frames (ending FF): {len(abort_frames)}")
    print(f"Valid frames: {len(valid_frames)}")
    print()
    
    # Analyze valid frames only
    successful_decryptions = 0
    total_energy_values = []
    all_timestamps = []
    
    print("🔍 ANALYZING VALID FRAMES:")
    print("-" * 40)
    
    for i, frame_hex in enumerate(valid_frames):
        frame_data = parse_frame(frame_hex)
        if not frame_data:
            continue
            
        # Decrypt frame
        decrypted = decrypt_frame(frame_data['encrypted_data'], frame_data['frame_counter'], customer_key)
        
        if decrypted:
            successful_decryptions += 1
            
            # Find energy values
            energy_values = analyze_cosem_data(decrypted)
            if energy_values:
                for ev in energy_values:
                    total_energy_values.append({
                        'frame_num': i + 1,
                        'frame_counter': frame_data['frame_counter'],
                        'kwh': ev['kwh_display'],
                        'raw_value': ev['value']
                    })
            
            # Find timestamps
            timestamps = find_timestamps(decrypted)
            for ts in timestamps:
                all_timestamps.append({
                    'frame_num': i + 1,
                    'frame_counter': frame_data['frame_counter'],
                    'timestamp': ts['timestamp'],
                    'datetime': ts['datetime']
                })
    
    print(f"✅ Successfully decrypted: {successful_decryptions}/{len(valid_frames)} valid frames")
    print(f"🔋 Energy values found: {len(total_energy_values)}")
    print(f"⏰ Timestamps found: {len(all_timestamps)}")
    print()
    
    # Show energy progression
    if total_energy_values:
        print("🔋 ENERGY VALUES (filtered, valid frames only):")
        print("-" * 50)
        for ev in sorted(total_energy_values, key=lambda x: x['frame_counter'])[:10]:  # Show first 10
            print(f"Frame {ev['frame_num']:3d} | Counter: {ev['frame_counter']:10x} | Energy: {ev['kwh']:8.3f} kWh")
        
        if len(total_energy_values) > 10:
            print(f"... ({len(total_energy_values) - 10} more energy values)")
        
        # Show range
        energy_values_sorted = sorted([ev['kwh'] for ev in total_energy_values])
        print(f"\n📈 Energy range: {energy_values_sorted[0]:.3f} - {energy_values_sorted[-1]:.3f} kWh")
        print()
    
    # Show timestamp progression  
    if all_timestamps:
        print("⏰ TIMESTAMPS (filtered, valid frames only):")
        print("-" * 50)
        unique_timestamps = {}
        for ts in all_timestamps:
            if ts['timestamp'] not in unique_timestamps:
                unique_timestamps[ts['timestamp']] = ts
        
        for ts in sorted(unique_timestamps.values(), key=lambda x: x['timestamp'])[:10]:  # Show first 10
            print(f"Frame {ts['frame_num']:3d} | Counter: {ts['frame_counter']:10x} | Time: {ts['datetime']}")
        
        if len(unique_timestamps) > 10:
            print(f"... ({len(unique_timestamps) - 10} more unique timestamps)")
        print()
    
    # Show some abort frame examples
    print("🚫 ABORT FRAME EXAMPLES (ending with FF):")
    print("-" * 45)
    for i, abort_frame in enumerate(abort_frames[:5]):  # Show first 5 abort frames
        print(f"Abort {i+1:2d}: {abort_frame[:50]}...ff")
    
    if len(abort_frames) > 5:
        print(f"... ({len(abort_frames) - 5} more abort frames)")
    
    print("\n✅ Analysis complete - abort frames filtered out!")

if __name__ == "__main__":
    main()