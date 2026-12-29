#!/usr/bin/env python3
"""
Debug the position of the DLMS Security Control byte (0x96)
"""

def analyze_dlms_structure():
    # From our manual analysis
    test_hex = "7E3B3D02A4B4F1DE003B284D4B5A5775034F02968A8BF7B4A0EF8E82E16F0B3652D1EA36FA77EE914593FB5AC1A3FCA07E"
    
    print("=== DLMS Structure Analysis ===")
    
    payload_bytes = bytes.fromhex(test_hex)
    inner_data = payload_bytes[1:-1]  # Remove 7E delimiters
    
    print(f"Full inner data: {inner_data.hex()}")
    print(f"  Positions 0-1 (Address+Control): {inner_data[0:2].hex()}")
    print(f"  Fixed header [2-18]: {inner_data[2:19].hex()}")
    print(f"  Variable data [19:-2]: {inner_data[19:-2].hex()}")
    print()
    
    # Let's find the 0x96 byte
    for i, byte in enumerate(inner_data):
        if byte == 0x96:
            print(f"Found 0x96 at position {i}")
            print(f"  This is {'in fixed header' if i < 19 else 'in variable data' if i < len(inner_data)-2 else 'in FCS'}")
            if i < 19:
                print(f"  Position {i} in fixed header: {inner_data[i-2:i+3].hex()}")
            else:
                rel_pos = i - 19
                print(f"  Position {rel_pos} in variable data: {inner_data[i-2:i+3].hex()}")
    
    print()
    print("Analysis:")
    print(f"  Address: 0x{inner_data[0]:02X} (HDLC)")
    print(f"  Control: 0x{inner_data[1]:02X} (HDLC)")
    print(f"  Byte at pos 18: 0x{inner_data[18]:02X} (last of fixed header)")
    print(f"  Byte at pos 19: 0x{inner_data[19]:02X} (first of variable data)")
    print()
    print("The 0x96 at position 18 is likely the DLMS Security Control byte")
    print("The variable data starting at position 19 contains the encrypted DLMS payload")

if __name__ == "__main__":
    analyze_dlms_structure()