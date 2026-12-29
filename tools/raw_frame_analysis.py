#!/usr/bin/env python3

"""
Raw frame analysis to understand the actual HDLC structure
"""

def analyze_raw_frames(filename: str):
    """Compare raw frames byte by byte to find variations"""
    
    frames = []
    with open(filename, 'r') as f:
        for line in f:
            line = line.strip()
            if line:
                frames.append(bytes.fromhex(line))
    
    print(f"🔍 RAW FRAME COMPARISON ANALYSIS")
    print(f"Loaded {len(frames)} frames")
    print("=" * 80)
    
    # Find the minimum frame length
    min_length = min(len(frame) for frame in frames)
    max_length = max(len(frame) for frame in frames)
    
    print(f"Frame lengths: {min_length} to {max_length} bytes")
    
    # Compare first few frames byte by byte
    print(f"\n📊 BYTE-BY-BYTE COMPARISON (first 5 frames, first 30 bytes):")
    print("Pos: ", end="")
    for i in range(min(30, min_length)):
        print(f"{i:2d} ", end="")
    print()
    
    for frame_idx in range(min(5, len(frames))):
        frame = frames[frame_idx]
        print(f"F{frame_idx+1}: ", end="")
        for byte_idx in range(min(30, len(frame))):
            print(f"{frame[byte_idx]:02x} ", end="")
        print()
    
    # Find positions where bytes vary between frames
    print(f"\n🎯 POSITIONS WITH VARIATIONS:")
    varying_positions = []
    
    for pos in range(min_length):
        values_at_pos = set(frame[pos] for frame in frames)
        if len(values_at_pos) > 1:
            varying_positions.append(pos)
            if len(varying_positions) <= 20:  # Show first 20 varying positions
                values_list = sorted(list(values_at_pos))
                print(f"   Position {pos:2d}: {len(values_at_pos)} different values: {[f'0x{v:02x}' for v in values_list[:8]]}")
    
    print(f"\nTotal varying positions: {len(varying_positions)}")
    print(f"First 10 varying positions: {varying_positions[:10]}")
    
    # Look for potential frame counter sequences
    print(f"\n🔢 LOOKING FOR SEQUENTIAL PATTERNS:")
    
    # Check 4-byte sequences at varying positions
    for start_pos in varying_positions[:10]:  # Check first 10 varying positions
        if start_pos + 4 <= min_length:
            print(f"\n   4-byte sequence starting at position {start_pos}:")
            values = []
            for frame in frames[:10]:  # Check first 10 frames
                if len(frame) > start_pos + 3:
                    value = int.from_bytes(frame[start_pos:start_pos+4], 'big')
                    values.append(value)
            
            print(f"      Values: {values[:5]}")
            
            # Check if values are increasing
            if len(values) > 1:
                differences = [values[i+1] - values[i] for i in range(len(values)-1)]
                increasing = sum(1 for d in differences if d > 0)
                print(f"      Increasing pairs: {increasing}/{len(differences)}")
                if increasing > len(differences) * 0.7:
                    print(f"      🎯 POTENTIAL FRAME COUNTER SEQUENCE!")
    
    # Also check 2-byte sequences
    print(f"\n🔢 CHECKING 2-BYTE SEQUENCES:")
    for start_pos in varying_positions[:10]:
        if start_pos + 2 <= min_length:
            values = []
            for frame in frames[:10]:
                if len(frame) > start_pos + 1:
                    value = int.from_bytes(frame[start_pos:start_pos+2], 'big')
                    values.append(value)
            
            if len(set(values)) > len(values) * 0.5:  # At least 50% unique values
                differences = [values[i+1] - values[i] for i in range(len(values)-1)]
                increasing = sum(1 for d in differences if d > 0)
                if increasing > len(differences) * 0.5:
                    print(f"   Position {start_pos}: {values[:5]} (inc: {increasing}/{len(differences)})")

def analyze_frame_segments(filename: str):
    """Analyze different segments of frames"""
    
    frames = []
    with open(filename, 'r') as f:
        for line in f:
            line = line.strip()
            if line:
                frames.append(bytes.fromhex(line))
    
    print(f"\n📋 FRAME SEGMENT ANALYSIS")
    print("=" * 50)
    
    # Look at different segments
    segments = [
        ("Header (0-10)", 0, 10),
        ("Middle (10-20)", 10, 20),
        ("End section (-10 to -1)", -10, None),
        ("Pre-data (0-15)", 0, 15),
        ("Post-header (15-25)", 15, 25)
    ]
    
    for segment_name, start, end in segments:
        print(f"\n{segment_name}:")
        
        for i, frame in enumerate(frames[:3]):
            if end is None:
                segment = frame[start:]
            else:
                segment = frame[start:end]
            print(f"   Frame {i+1}: {segment.hex()}")

def main():
    filename = "optimized_frames.log"
    analyze_raw_frames(filename)
    analyze_frame_segments(filename)

if __name__ == "__main__":
    main()