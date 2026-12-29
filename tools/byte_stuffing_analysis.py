#!/usr/bin/env python3

"""
Analyze HDLC byte stuffing (0x7D escape sequences) and MSB flag interpretation
for Iskra AM550 frames according to HDLC standards
"""

import struct
from typing import List, Dict, Optional, Tuple
from Crypto.Cipher import AES
from Crypto.Util import Counter

def analyze_byte_stuffing_in_frames(filename: str):
    """Analyze frames for HDLC byte stuffing patterns"""
    
    print("🔍 HDLC BYTE STUFFING ANALYSIS")
    print("=" * 60)
    
    frames = []
    with open(filename, 'r') as f:
        for line_num, line in enumerate(f, 1):
            if line_num > 5:  # Analyze first 5 frames
                break
            line = line.strip()
            if line:
                frame_bytes = bytes.fromhex(line)
                frames.append((line_num, frame_bytes, line))
    
    for line_num, frame_bytes, hex_string in frames:
        print(f"\n{'='*20} FRAME {line_num} {'='*20}")
        print(f"Raw hex: {hex_string}")
        print(f"Length: {len(frame_bytes)} bytes")
        
        # Look for 0x7D escape sequences
        stuffed_positions = []
        for i, byte in enumerate(frame_bytes):
            if byte == 0x7D:
                stuffed_positions.append(i)
        
        print(f"🔍 BYTE STUFFING ANALYSIS:")
        if stuffed_positions:
            print(f"   Found 0x7D at positions: {stuffed_positions}")
            for pos in stuffed_positions:
                if pos + 1 < len(frame_bytes):
                    next_byte = frame_bytes[pos + 1]
                    unstuffed_byte = next_byte ^ 0x20
                    print(f"   Position {pos}: 0x7D 0x{next_byte:02X} -> 0x{unstuffed_byte:02X}")
                    
                    # Show context
                    start = max(0, pos - 3)
                    end = min(len(frame_bytes), pos + 4)
                    context = frame_bytes[start:end]
                    print(f"   Context: {context.hex()}")
        else:
            print("   ✅ No 0x7D byte stuffing found in this frame")
        
        # Apply unstuffing and compare
        unstuffed_frame = unstuff_hdlc_frame(frame_bytes)
        if unstuffed_frame != frame_bytes:
            print(f"\n📋 AFTER UNSTUFFING:")
            print(f"   Original:  {frame_bytes.hex()}")
            print(f"   Unstuffed: {unstuffed_frame.hex()}")
            print(f"   Length change: {len(frame_bytes)} -> {len(unstuffed_frame)} bytes")
            
            # Re-analyze frame structure after unstuffing
            analyze_frame_structure_after_unstuffing(line_num, unstuffed_frame)
        else:
            print("   No changes after unstuffing")

def unstuff_hdlc_frame(frame_data: bytes) -> bytes:
    """Apply HDLC byte unstuffing (remove 0x7D escape sequences)"""
    if not frame_data:
        return b''
    
    unstuffed = bytearray()
    i = 0
    while i < len(frame_data):
        if frame_data[i] == 0x7D and i + 1 < len(frame_data):
            # Escape sequence: XOR next byte with 0x20
            next_byte = frame_data[i + 1]
            unstuffed_byte = next_byte ^ 0x20
            unstuffed.append(unstuffed_byte)
            print(f"     Unstuffing: 0x7D 0x{next_byte:02X} -> 0x{unstuffed_byte:02X}")
            i += 2
        else:
            unstuffed.append(frame_data[i])
            i += 1
    
    return bytes(unstuffed)

def analyze_frame_structure_after_unstuffing(frame_num: int, unstuffed_frame: bytes):
    """Analyze frame structure after applying unstuffing"""
    
    print(f"\n🔍 FRAME {frame_num} STRUCTURE AFTER UNSTUFFING:")
    
    if len(unstuffed_frame) < 20:
        print("   Frame too short for detailed analysis")
        return
    
    # Show byte-by-byte breakdown
    print(f"   Byte-by-byte (first 25 bytes):")
    for i in range(min(25, len(unstuffed_frame))):
        byte_val = unstuffed_frame[i]
        desc = get_byte_description(i, byte_val)
        print(f"   Byte {i:2d}: 0x{byte_val:02X} ({byte_val:3d}) - {desc}")
    
    # Look for MSB flag after unstuffing
    if len(unstuffed_frame) >= 20:
        # Based on your code, MSB should be at position 18 in unstuffed data
        msb_position = 18
        if msb_position < len(unstuffed_frame):
            msb_byte = unstuffed_frame[msb_position]
            analyze_msb_byte_detailed(msb_byte, msb_position)
    
    # Look for frame counter after unstuffing
    find_frame_counter_after_unstuffing(unstuffed_frame)

def get_byte_description(position: int, byte_value: int) -> str:
    """Get description of what a byte at a specific position might represent"""
    
    if position == 0:
        if byte_value == 0x7E:
            return "HDLC Flag"
        else:
            return f"Non-standard start (expected 0x7E)"
    elif position == 1:
        return f"HDLC Format/Type"
    elif position <= 3:
        return "HDLC Address/Control"
    elif position <= 19:
        return "HDLC Header/System Info"
    elif position == 18:
        return "MSB/Security Control (per your code)"
    elif position >= 20:
        return "Frame Counter/Data"
    else:
        return "Header"

def analyze_msb_byte_detailed(msb_byte: int, position: int):
    """Detailed analysis of MSB byte interpretation"""
    
    print(f"\n🎯 MSB BYTE ANALYSIS (Position {position}):")
    print(f"   Value: 0x{msb_byte:02X} ({msb_byte:3d})")
    
    # Show binary representation
    binary = format(msb_byte, '08b')
    print(f"   Binary: {binary[:4]} {binary[4:]} (bits 7-0)")
    
    # Bit-by-bit analysis
    print(f"   Bit analysis:")
    for bit in range(7, -1, -1):
        bit_value = (msb_byte >> bit) & 1
        bit_meaning = get_bit_meaning(bit, bit_value)
        print(f"     Bit {bit}: {bit_value} - {bit_meaning}")
    
    # Your code's interpretation
    print(f"\n📋 YOUR CODE'S INTERPRETATION:")
    msb_flag = (msb_byte >> 7) & 1
    is_continuation = msb_flag == 1
    is_end_marker = msb_flag == 0
    
    print(f"   MSB flag (bit 7): {msb_flag}")
    print(f"   Is continuation: {is_continuation}")
    print(f"   Is end marker: {is_end_marker}")
    
    # Special pattern checks from your code
    if msb_byte == 0x95:
        print(f"   🔐 SPECIAL: 0x95 = Encrypted continuation data")
    elif msb_byte == 0x15:
        print(f"   🏁 SPECIAL: 0x15 = End marker for encrypted data")
    
    # DLMS Security Control interpretation
    print(f"\n🔒 DLMS SECURITY INTERPRETATION:")
    if 0x10 <= msb_byte <= 0x3F:
        security_suite = (msb_byte >> 4) & 0x0F
        security_policy = msb_byte & 0x0F
        print(f"   Valid DLMS Security Control")
        print(f"   Security Suite: {security_suite}")
        print(f"   Security Policy: {security_policy}")
    else:
        print(f"   Not a standard DLMS Security Control byte")

def get_bit_meaning(bit_position: int, bit_value: int) -> str:
    """Get meaning of specific bits in context of HDLC/DLMS"""
    
    meanings = {
        7: {0: "End frame/No continuation", 1: "Continuation frame"},
        6: {0: "Reserved/Unused", 1: "Reserved/Set"},
        5: {0: "Reserved/Unused", 1: "Reserved/Set"},
        4: {0: "No encryption", 1: "Encryption enabled"},
        3: {0: "Security bit 0", 1: "Security bit 1"},
        2: {0: "Security bit 0", 1: "Security bit 1"},
        1: {0: "Security bit 0", 1: "Security bit 1"},
        0: {0: "Security bit 0", 1: "Security bit 1"}
    }
    
    if bit_position in meanings and bit_value in meanings[bit_position]:
        return meanings[bit_position][bit_value]
    else:
        return f"Unknown meaning"

def find_frame_counter_after_unstuffing(unstuffed_frame: bytes):
    """Look for frame counter in unstuffed frame"""
    
    print(f"\n🔢 FRAME COUNTER SEARCH AFTER UNSTUFFING:")
    
    # Try different positions for frame counter
    counter_candidates = []
    
    for start_pos in range(min(25, len(unstuffed_frame) - 4)):
        if start_pos + 4 <= len(unstuffed_frame):
            # 4-byte counter (big-endian)
            try:
                counter_be = struct.unpack('>I', unstuffed_frame[start_pos:start_pos+4])[0]
                if 1000 <= counter_be <= 100000000:  # Reasonable range
                    counter_candidates.append((start_pos, counter_be, '4-byte BE', unstuffed_frame[start_pos:start_pos+4].hex()))
            except:
                pass
            
            # 4-byte counter (little-endian)
            try:
                counter_le = struct.unpack('<I', unstuffed_frame[start_pos:start_pos+4])[0]
                if 1000 <= counter_le <= 100000000:  # Reasonable range
                    counter_candidates.append((start_pos, counter_le, '4-byte LE', unstuffed_frame[start_pos:start_pos+4].hex()))
            except:
                pass
        
        if start_pos + 2 <= len(unstuffed_frame):
            # 2-byte counter
            try:
                counter_2be = struct.unpack('>H', unstuffed_frame[start_pos:start_pos+2])[0]
                if 1000 <= counter_2be <= 65535:
                    counter_candidates.append((start_pos, counter_2be, '2-byte BE', unstuffed_frame[start_pos:start_pos+2].hex()))
            except:
                pass
    
    print(f"   Potential frame counters after unstuffing:")
    for pos, value, encoding, hex_val in counter_candidates[:10]:  # Show top 10
        print(f"     Pos {pos:2d}: {value:10d} ({encoding}) = 0x{hex_val}")

def test_decryption_with_unstuffing(filename: str, encryption_key: str):
    """Test decryption using unstuffed frames"""
    
    print(f"\n🔓 TESTING DECRYPTION WITH UNSTUFFED FRAMES")
    print("=" * 55)
    
    key = bytes.fromhex(encryption_key)
    
    with open(filename, 'r') as f:
        for line_num, line in enumerate(f, 1):
            if line_num > 2:  # Test first 2 frames
                break
                
            line = line.strip()
            if not line:
                continue
                
            print(f"\n🔍 FRAME {line_num} DECRYPTION TEST:")
            frame_bytes = bytes.fromhex(line)
            
            # Apply unstuffing
            unstuffed_frame = unstuff_hdlc_frame(frame_bytes)
            
            print(f"   Original length: {len(frame_bytes)} bytes")
            print(f"   Unstuffed length: {len(unstuffed_frame)} bytes")
            
            if len(unstuffed_frame) < 25:
                print("   Frame too short after unstuffing")
                continue
            
            # Try decryption with different frame counter positions after unstuffing
            for fc_pos in [19, 20, 21, 22]:  # Try different positions
                if fc_pos + 4 <= len(unstuffed_frame):
                    try:
                        # Extract frame counter from unstuffed frame
                        frame_counter_bytes = unstuffed_frame[fc_pos:fc_pos+4]
                        frame_counter = struct.unpack('>I', frame_counter_bytes)[0]
                        
                        # Try decryption
                        system_title = b"ISKRAAM5"
                        nonce = system_title + frame_counter_bytes + b'\x30\x00\x00\x02'
                        
                        # Encrypted data starts after frame counter
                        ciphertext = unstuffed_frame[fc_pos+4:]
                        
                        ctr = Counter.new(128, initial_value=1)
                        cipher = AES.new(key, AES.MODE_CTR, counter=ctr)
                        decrypted = cipher.decrypt(ciphertext)
                        
                        # Check for energy values
                        energy_values = []
                        for pos in range(len(decrypted) - 1):
                            try:
                                val16 = struct.unpack('>H', decrypted[pos:pos+2])[0]
                                if 16000 <= val16 <= 17000:
                                    energy_values.append(val16)
                            except:
                                pass
                        
                        if energy_values:
                            print(f"   ✅ FC at pos {fc_pos}: Counter {frame_counter}, found {len(set(energy_values))} energy values: {list(set(energy_values))[:3]}")
                        else:
                            print(f"   ❌ FC at pos {fc_pos}: Counter {frame_counter}, no energy values")
                            
                    except Exception as e:
                        print(f"   ❌ FC at pos {fc_pos}: Decryption failed - {str(e)[:50]}")

def compare_stuffed_vs_unstuffed_analysis(filename: str):
    """Compare frame analysis before and after unstuffing"""
    
    print(f"\n⚖️  STUFFED vs UNSTUFFED COMPARISON")
    print("=" * 50)
    
    with open(filename, 'r') as f:
        first_line = f.readline().strip()
    
    if not first_line:
        print("No data to analyze")
        return
    
    frame_bytes = bytes.fromhex(first_line)
    unstuffed_frame = unstuff_hdlc_frame(frame_bytes)
    
    print(f"📊 COMPARISON RESULTS:")
    print(f"   Original frame: {len(frame_bytes)} bytes")
    print(f"   Unstuffed frame: {len(unstuffed_frame)} bytes")
    print(f"   Difference: {len(frame_bytes) - len(unstuffed_frame)} bytes removed")
    
    if frame_bytes == unstuffed_frame:
        print(f"   ✅ No byte stuffing detected - frames are identical")
    else:
        print(f"   🔍 Byte stuffing detected - frames differ")
        
        # Show differences
        print(f"\n   Byte-by-byte differences:")
        orig_pos = 0
        unstuff_pos = 0
        
        while orig_pos < len(frame_bytes) and unstuff_pos < len(unstuffed_frame):
            if frame_bytes[orig_pos] == 0x7D and orig_pos + 1 < len(frame_bytes):
                next_byte = frame_bytes[orig_pos + 1]
                unstuffed_byte = next_byte ^ 0x20
                print(f"   Pos {orig_pos}-{orig_pos+1}: 0x7D 0x{next_byte:02X} -> 0x{unstuffed_byte:02X}")
                orig_pos += 2
                unstuff_pos += 1
            else:
                orig_pos += 1
                unstuff_pos += 1

def main():
    filename = "optimized_frames.log"
    encryption_key = "5913F89BDEDBF557D3A2C85442856C98"
    
    print("🔍 HDLC BYTE STUFFING AND MSB FLAG ANALYSIS")
    print("=" * 70)
    
    # Analyze byte stuffing in frames
    analyze_byte_stuffing_in_frames(filename)
    
    # Test decryption with unstuffing
    test_decryption_with_unstuffing(filename, encryption_key)
    
    # Compare stuffed vs unstuffed
    compare_stuffed_vs_unstuffed_analysis(filename)

if __name__ == "__main__":
    main()