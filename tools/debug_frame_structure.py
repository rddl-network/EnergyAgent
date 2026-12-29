#!/usr/bin/env python3
"""
Debug HDLC frame structure to understand what we're concatenating
"""

from app.energy_agent.smart_meter_reader.dhlc_blocks import SmartMeterPayloadExtractor

def analyze_frame_structure():
    # Take first couple frames from the test data - simple valid HDLC frames
    test_hex = "7E3B3D02A4B4F1DE003B284D4B5A5775034F02968A8BF7B4A0EF8E82E16F0B3652D1EA36FA77EE914593FB5AC1A3FCA07E"
    
    extractor = SmartMeterPayloadExtractor()
    data_blocks = extractor.process_hex_payload(test_hex)
    
    print("=== Frame Structure Analysis ===")
    
    # The frames are already processed by process_hex_payload, let's examine the block
    if data_blocks:
        block = data_blocks[0]
        print(f"Data block size: {block['total_size']} bytes")
        print(f"From {block['frame_count']} frames")
        print(f"Average per frame: {block['total_size'] / block['frame_count']:.1f} bytes")
        print()
    
    # Let's also manually parse one frame to understand the structure
    payload_bytes = bytes.fromhex(test_hex)
    
    # Find first frame manually
    start_idx = 0
    if payload_bytes[start_idx] == 0x7E:
        # Find next 7E
        for end_idx in range(start_idx + 1, len(payload_bytes)):
            if payload_bytes[end_idx] == 0x7E:
                frame_data = payload_bytes[start_idx:end_idx+1]
                print(f"Manual frame analysis:")
                print(f"  Frame size: {len(frame_data)} bytes")
                print(f"  Frame data: {frame_data.hex()}")
                
                # Parse without 7E delimiters
                inner_data = frame_data[1:-1]  # Remove start/end 7E
                print(f"  Inner data: {inner_data.hex()}")
                print(f"  Inner data size: {len(inner_data)} bytes")
        print(f"Frame {i+1}:")
        print(f"  Total frame size: {frame.end_pos - frame.start_pos + 1} bytes")
        print(f"  Raw frame data: {frame.complete_frame_data.hex()}")
        print(f"  Unstuffed data length: {len(frame.unstuffed_data)} bytes")
        print(f"  Fixed header (19 bytes): {frame.fixed_header.hex()}")
        print(f"  Variable data length: {len(frame.variable_data)} bytes")
        print(f"  Variable data: {frame.variable_data.hex()}")
        print(f"  Payload data length: {len(frame.get_payload_data())} bytes")
        print(f"  Payload data: {frame.get_payload_data().hex()}")
        print(f"  FCS: 0x{frame.fcs:04X}")
        print()
        
        break
                
        print()

if __name__ == "__main__":
    analyze_frame_structure()