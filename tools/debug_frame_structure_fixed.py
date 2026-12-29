#!/usr/bin/env python3
"""
Debug HDLC frame structure to understand what we're concatenating
"""

def analyze_frame_structure():
    # Take first couple frames from the test data - simple valid HDLC frames
    test_hex = "7E3B3D02A4B4F1DE003B284D4B5A5775034F02968A8BF7B4A0EF8E82E16F0B3652D1EA36FA77EE914593FB5AC1A3FCA07E"
    
    print("=== Frame Structure Analysis ===")
    
    # Let's manually parse the frame to understand the structure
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
                
                # Break down the structure
                print(f"  Structure breakdown:")
                print(f"    Address [0]: 0x{inner_data[0]:02X}")
                print(f"    Control [1]: 0x{inner_data[1]:02X}")
                print(f"    Fixed header [0-18]: {inner_data[0:19].hex()}")
                if len(inner_data) > 21:  # Header + at least 1 byte + FCS
                    variable_data = inner_data[19:-2]
                    print(f"    Variable data [19:-2]: {variable_data.hex()} ({len(variable_data)} bytes)")
                    print(f"    FCS [-2:]: {inner_data[-2:].hex()}")
                else:
                    print(f"    No variable data (frame too short)")
                
                break
                
        print()

if __name__ == "__main__":
    analyze_frame_structure()