#!/usr/bin/env python3
"""
Analyze the relationship between frame counters and frame positions/IDs
"""

import binascii
from Crypto.Cipher import AES
from Crypto.Util import Counter
import struct
from datetime import datetime

def analyze_counter_vs_position():
    """Analyze frame counters vs their position in the log file"""
    encryption_key = '5913F89BDEDBF557D3A2C85442856C98'
    
    with open('../optimized_frames.log', 'r') as f:
        all_frames = [line.strip() for line in f if line.strip()]
    
    print("🔍 ANALYZING FRAME COUNTERS VS POSITIONS")
    print("=" * 44)
    print(f"Total frames in file: {len(all_frames)}")
    print()
    
    frame_data = []
    
    # Extract counter from each frame
    for i, frame_hex in enumerate(all_frames):
        frame_bytes = bytes.fromhex(frame_hex.replace(' ', ''))
        
        if len(frame_bytes) >= 22:
            # Frame counter at bytes 20-21
            frame_counter = struct.unpack('>H', frame_bytes[20:22])[0]
            
            frame_info = {
                'file_position': i + 1,  # 1-indexed position in file
                'frame_counter': frame_counter,
                'hex_counter': f"0x{frame_counter:04x}",
                'frame_length': len(frame_bytes),
                'ending': frame_hex.strip()[-2:].upper()
            }
            frame_data.append(frame_info)
        else:
            print(f"   ⚠️  Frame {i+1}: Too short ({len(frame_bytes)} bytes)")
    
    print("📊 FRAME COUNTER ANALYSIS:")
    print("-" * 27)
    print("Pos | Counter | Hex    | Length | End | Counter Diff | Position Diff")
    print("----|---------|--------|--------|-----|--------------|---------------")
    
    prev_counter = None
    prev_position = None
    
    for frame in frame_data[:20]:  # Show first 20 frames
        counter_diff = ""
        position_diff = ""
        
        if prev_counter is not None:
            counter_diff = f"{frame['frame_counter'] - prev_counter:+6d}"
            position_diff = f"{frame['file_position'] - prev_position:+3d}"
        
        print(f"{frame['file_position']:3d} | {frame['frame_counter']:7d} | {frame['hex_counter']:6s} | "
              f"{frame['frame_length']:6d} | {frame['ending']:3s} | {counter_diff:12s} | {position_diff:13s}")
        
        prev_counter = frame['frame_counter']
        prev_position = frame['file_position']
    
    if len(frame_data) > 20:
        print(f"... ({len(frame_data) - 20} more frames)")
    
    # Statistical analysis
    print(f"\n📈 STATISTICAL ANALYSIS:")
    print("-" * 25)
    
    counters = [f['frame_counter'] for f in frame_data]
    positions = [f['file_position'] for f in frame_data]
    
    print(f"Counter range: {min(counters)} - {max(counters)}")
    print(f"Counter span: {max(counters) - min(counters)}")
    print(f"Position range: {min(positions)} - {max(positions)}")
    print(f"Average counter: {sum(counters) / len(counters):.1f}")
    
    # Check if counters are sequential
    sorted_by_counter = sorted(frame_data, key=lambda x: x['frame_counter'])
    sorted_by_position = sorted(frame_data, key=lambda x: x['file_position'])
    
    counter_sequential = all(
        sorted_by_counter[i]['frame_counter'] <= sorted_by_counter[i+1]['frame_counter']
        for i in range(len(sorted_by_counter) - 1)
    )
    
    position_sequential = all(
        sorted_by_position[i]['file_position'] <= sorted_by_position[i+1]['file_position']
        for i in range(len(sorted_by_position) - 1)
    )
    
    print(f"Counters are sequential: {counter_sequential}")
    print(f"Positions are sequential: {position_sequential}")
    
    # Correlation analysis
    print(f"\n🔄 COUNTER vs POSITION CORRELATION:")
    print("-" * 37)
    
    # Check if file order matches counter order
    counter_order_matches = True
    for i in range(len(frame_data) - 1):
        curr_counter = frame_data[i]['frame_counter']
        next_counter = frame_data[i + 1]['frame_counter']
        
        # Allow for some variance due to timestamps/buffering
        if abs(next_counter - curr_counter) > 50000:  # Large jump threshold
            counter_order_matches = False
            break
    
    if counter_order_matches:
        print("✅ Frame counters generally follow file order")
    else:
        print("❌ Frame counters do NOT follow file order")
        print("   → Frames may be logged out of chronological order")
        print("   → Or counter represents something other than sequence")

def investigate_counter_meaning():
    """Investigate what the frame counter actually represents"""
    print(f"\n🧐 INVESTIGATING COUNTER MEANING:")
    print("-" * 34)
    
    encryption_key = '5913F89BDEDBF557D3A2C85442856C98'
    
    with open('../optimized_frames.log', 'r') as f:
        all_frames = [line.strip() for line in f if line.strip()]
    
    counter_timestamp_pairs = []
    
    # Extract counters and timestamps from decrypted data
    for i, frame_hex in enumerate(all_frames[:10]):  # Analyze first 10 frames
        frame_bytes = bytes.fromhex(frame_hex.replace(' ', ''))
        
        if len(frame_bytes) >= 22:
            frame_counter = struct.unpack('>H', frame_bytes[20:22])[0]
            
            # Try to decrypt and get timestamps
            try:
                key = bytes.fromhex(encryption_key)
                ciphertext = frame_bytes[22:-3]
                
                system_title = b"ISKRAAM5"
                nonce = system_title + frame_bytes[20:22] + b'\x00\x00' + bytes([0x30]) + b'\x00\x00\x02'
                
                ctr = Counter.new(128, initial_value=1)
                cipher = AES.new(key, AES.MODE_CTR, counter=ctr)
                decrypted = cipher.decrypt(ciphertext)
                
                # Find timestamps in decrypted data
                timestamps = []
                for j in range(len(decrypted) - 3):
                    try:
                        timestamp = struct.unpack('>I', decrypted[j:j+4])[0]
                        if 1577836800 < timestamp < 1893456000:  # 2020-2030
                            timestamps.append(timestamp)
                    except:
                        pass
                
                if timestamps:
                    # Use the first timestamp as representative
                    primary_timestamp = min(timestamps)
                    dt = datetime.fromtimestamp(primary_timestamp)
                    
                    counter_timestamp_pairs.append({
                        'position': i + 1,
                        'counter': frame_counter,
                        'timestamp': primary_timestamp,
                        'datetime': dt,
                        'total_timestamps': len(set(timestamps))
                    })
                    
            except Exception as e:
                pass
    
    # Analyze counter vs timestamp correlation
    print("Frame | Counter | Timestamp  | DateTime            | TS Count")
    print("------|---------|------------|---------------------|----------")
    
    for pair in counter_timestamp_pairs:
        print(f"{pair['position']:5d} | {pair['counter']:7d} | {pair['timestamp']:10d} | "
              f"{pair['datetime'].strftime('%Y-%m-%d %H:%M:%S')} | {pair['total_timestamps']:8d}")
    
    # Check correlation patterns
    if len(counter_timestamp_pairs) >= 2:
        print(f"\n🔍 CORRELATION PATTERNS:")
        print("-" * 25)
        
        # Sort by counter and by timestamp
        by_counter = sorted(counter_timestamp_pairs, key=lambda x: x['counter'])
        by_timestamp = sorted(counter_timestamp_pairs, key=lambda x: x['timestamp'])
        
        counter_time_correlation = True
        for i in range(len(by_counter) - 1):
            counter_increases = by_counter[i+1]['counter'] > by_counter[i]['counter']
            time_increases = by_counter[i+1]['timestamp'] > by_counter[i]['timestamp']
            
            if counter_increases != time_increases:
                counter_time_correlation = False
                break
        
        if counter_time_correlation:
            print("✅ Frame counters correlate with timestamps")
            print("   → Counter likely represents time-based sequence")
        else:
            print("❌ Frame counters do NOT correlate with timestamps")
            print("   → Counter may represent something else:")
            print("     - Message sequence number")
            print("     - Buffer position")
            print("     - Internal meter state")
        
        # Check if counter could be time-derived
        print(f"\n⏰ TIME-BASED COUNTER ANALYSIS:")
        print("-" * 31)
        
        for pair in counter_timestamp_pairs[:5]:
            # Try various time-based counter theories
            timestamp = pair['timestamp']
            counter = pair['counter']
            
            # Theory 1: Counter = timestamp & 0xFFFF (last 16 bits)
            time_counter1 = timestamp & 0xFFFF
            
            # Theory 2: Counter = (timestamp >> 4) & 0xFFFF (shifted)
            time_counter2 = (timestamp >> 4) & 0xFFFF
            
            # Theory 3: Counter = timestamp % 65536
            time_counter3 = timestamp % 65536
            
            print(f"Frame {pair['position']}: Counter={counter:5d}, Time&0xFFFF={time_counter1:5d}, "
                  f"(Time>>4)&0xFFFF={time_counter2:5d}, Time%65536={time_counter3:5d}")
            
            if abs(counter - time_counter1) < 100:
                print(f"   → Likely: Counter = timestamp & 0xFFFF")
            elif abs(counter - time_counter2) < 100:
                print(f"   → Likely: Counter = (timestamp >> 4) & 0xFFFF")
            elif abs(counter - time_counter3) < 100:
                print(f"   → Likely: Counter = timestamp % 65536")

def analyze_frame_ordering():
    """Analyze why frames might be ordered differently than their counters"""
    print(f"\n📋 FRAME ORDERING ANALYSIS:")
    print("-" * 29)
    
    with open('../optimized_frames.log', 'r') as f:
        all_frames = [line.strip() for line in f if line.strip()]
    
    frame_info = []
    for i, frame_hex in enumerate(all_frames):
        frame_bytes = bytes.fromhex(frame_hex.replace(' ', ''))
        if len(frame_bytes) >= 22:
            counter = struct.unpack('>H', frame_bytes[20:22])[0]
            frame_info.append({
                'file_pos': i + 1,
                'counter': counter,
                'ending': frame_hex.strip()[-2:].upper()
            })
    
    # Sort by counter to see "chronological" order
    sorted_by_counter = sorted(frame_info, key=lambda x: x['counter'])
    
    print("Chronological order (by counter) vs File order:")
    print("Counter | Chrono Pos | File Pos | Difference | Ending")
    print("--------|-----------|----------|------------|--------")
    
    for chrono_pos, frame in enumerate(sorted_by_counter[:15], 1):
        diff = frame['file_pos'] - chrono_pos
        print(f"{frame['counter']:7d} | {chrono_pos:9d} | {frame['file_pos']:8d} | {diff:+10d} | {frame['ending']:6s}")
    
    print(f"\n💡 INSIGHTS:")
    print("-" * 12)
    print("The difference between chronological order (by counter)")
    print("and file order suggests:")
    print("1. Frames were captured/logged in a different order than generated")
    print("2. Multiple communication sessions mixed together")
    print("3. Buffering or caching effects in the capture process")
    print("4. The log file may contain frames from different time periods")

def main():
    analyze_counter_vs_position()
    investigate_counter_meaning()
    analyze_frame_ordering()

if __name__ == "__main__":
    main()