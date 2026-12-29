#!/usr/bin/env python3

"""
Detailed frame structure analysis according to DLMS/COSEM standards
IEC 62056-5-3 Ed.3 - DLMS/COSEM frame structure
"""

import binascii
from typing import Dict, List, Tuple, Any, Optional
import struct
from datetime import datetime

def analyze_dlms_frame_structure(frame_hex: str) -> Dict:
    """Analyze frame structure according to DLMS/COSEM standards"""
    
    frame_bytes = bytes.fromhex(frame_hex.replace(' ', ''))
    
    analysis = {
        'total_length': len(frame_bytes),
        'layers': {},
        'raw_hex': frame_hex,
        'interpretations': []
    }
    
    print(f"🔍 DETAILED FRAME STRUCTURE ANALYSIS")
    print(f"Frame: {frame_hex}")
    print(f"Total Length: {len(frame_bytes)} bytes")
    print("=" * 80)
    
    # Show byte-by-byte breakdown
    print(f"📋 BYTE-BY-BYTE BREAKDOWN:")
    for i in range(len(frame_bytes)):
        byte_val = frame_bytes[i]
        print(f"  Byte {i:2d} (0x{i:02x}): 0x{byte_val:02x} ({byte_val:3d}) '{chr(byte_val) if 32 <= byte_val <= 126 else '.'}'")
    
    print(f"\n📊 LAYER ANALYSIS ACCORDING TO STANDARDS:")
    
    # Layer 1: Physical/Link Layer (HDLC-like)
    print(f"\n🔗 LAYER 1: HDLC/Physical Layer Analysis")
    print("-" * 50)
    
    if len(frame_bytes) >= 1:
        flag = frame_bytes[0]
        print(f"  Byte 0: Flag = 0x{flag:02x}")
        if flag == 0x7E:
            print(f"    ✅ Standard HDLC flag (0x7E)")
            analysis['layers']['hdlc_flag'] = 'standard'
        else:
            print(f"    ❓ Non-standard flag (expected 0x7E)")
            analysis['layers']['hdlc_flag'] = 'non-standard'
    
    if len(frame_bytes) >= 3:
        # HDLC address field (could be 1-2 bytes)
        addr_field = frame_bytes[1:3]
        print(f"  Bytes 1-2: Address = 0x{addr_field.hex()}")
        print(f"    Interpretation: Possible HDLC address field")
        analysis['layers']['hdlc_address'] = addr_field.hex()
    
    if len(frame_bytes) >= 4:
        control = frame_bytes[3]
        print(f"  Byte 3: Control = 0x{control:02x}")
        # HDLC control field interpretation
        if control & 0x01 == 0:
            print(f"    📋 I-frame (Information frame)")
            analysis['layers']['hdlc_control'] = 'I-frame'
        elif control & 0x03 == 0x01:
            print(f"    📋 S-frame (Supervisory frame)")
            analysis['layers']['hdlc_control'] = 'S-frame'
        else:
            print(f"    📋 U-frame (Unnumbered frame)")
            analysis['layers']['hdlc_control'] = 'U-frame'
    
    # Try to identify DLMS layer
    print(f"\n📡 LAYER 2: DLMS Layer Analysis")
    print("-" * 40)
    
    # Look for DLMS wrapper or LLC header
    possible_dlms_start = None
    for start_pos in range(min(10, len(frame_bytes))):
        if start_pos + 8 < len(frame_bytes):
            # Check for DLMS wrapper (starts with system title length)
            if frame_bytes[start_pos] in [0x00, 0x01, 0x08]:  # Common DLMS wrapper indicators
                print(f"  Possible DLMS start at byte {start_pos}: 0x{frame_bytes[start_pos]:02x}")
                possible_dlms_start = start_pos
                break
    
    # Look for encryption/security indicators
    print(f"\n🔒 LAYER 3: Security/Encryption Analysis")
    print("-" * 45)
    
    # Look for security control byte patterns
    security_positions = []
    for pos in range(len(frame_bytes)):
        byte_val = frame_bytes[pos]
        # Common DLMS security control values
        if byte_val in [0x30, 0x31, 0x32, 0x10, 0x11, 0x12]:
            security_positions.append((pos, byte_val))
            print(f"  Potential Security Control at byte {pos}: 0x{byte_val:02x}")
            
            # Interpret security control
            security_suite = (byte_val >> 4) & 0x0F
            security_policy = byte_val & 0x0F
            print(f"    Security Suite: {security_suite}")
            print(f"    Security Policy: {security_policy}")
    
    # Frame counter analysis
    print(f"\n🔢 FRAME COUNTER ANALYSIS")
    print("-" * 30)
    
    # Test different positions for frame counter
    counter_candidates = []
    
    for start_pos in range(min(20, len(frame_bytes) - 4)):
        if start_pos + 4 <= len(frame_bytes):
            # 4-byte counter (big-endian)
            counter_4be = struct.unpack('>I', frame_bytes[start_pos:start_pos+4])[0]
            counter_candidates.append((start_pos, counter_4be, '4-byte BE', frame_bytes[start_pos:start_pos+4].hex()))
            
            # 4-byte counter (little-endian)
            counter_4le = struct.unpack('<I', frame_bytes[start_pos:start_pos+4])[0]
            counter_candidates.append((start_pos, counter_4le, '4-byte LE', frame_bytes[start_pos:start_pos+4].hex()))
        
        if start_pos + 2 <= len(frame_bytes):
            # 2-byte counter (big-endian)
            counter_2be = struct.unpack('>H', frame_bytes[start_pos:start_pos+2])[0]
            counter_candidates.append((start_pos, counter_2be, '2-byte BE', frame_bytes[start_pos:start_pos+2].hex()))
            
            # 2-byte counter (little-endian)
            counter_2le = struct.unpack('<H', frame_bytes[start_pos:start_pos+2])[0]
            counter_candidates.append((start_pos, counter_2le, '2-byte LE', frame_bytes[start_pos:start_pos+2].hex()))
    
    print(f"  Frame Counter Candidates:")
    for pos, value, encoding, hex_val in counter_candidates:
        if 1000 <= value <= 100000:  # Reasonable counter range
            print(f"    Byte {pos:2d}: {value:8d} ({encoding}) = 0x{hex_val}")
    
    # Encrypted data identification
    print(f"\n🔐 ENCRYPTED DATA ANALYSIS")
    print("-" * 35)
    
    # Try to identify where encrypted data starts
    # Usually after: HDLC header + security control + frame counter + IV
    possible_data_starts = [10, 12, 14, 16, 18, 20, 22, 24]
    
    for data_start in possible_data_starts:
        if data_start < len(frame_bytes):
            remaining_bytes = len(frame_bytes) - data_start
            print(f"  If data starts at byte {data_start}: {remaining_bytes} bytes of encrypted data")
            
            # Check if this looks like encrypted data (should have good entropy)
            if remaining_bytes >= 16:
                data_sample = frame_bytes[data_start:data_start+16]
                unique_bytes = len(set(data_sample))
                print(f"    Entropy check: {unique_bytes}/16 unique bytes in first 16 bytes")
                if unique_bytes >= 12:  # Good entropy suggests encrypted data
                    print(f"    ✅ High entropy - likely encrypted data")
    
    # Check for authentication tag (GCM mode)
    print(f"\n🏷️  AUTHENTICATION TAG ANALYSIS")
    print("-" * 40)
    
    if len(frame_bytes) >= 16:
        potential_tag = frame_bytes[-16:]
        print(f"  Last 16 bytes (potential GCM tag): {potential_tag.hex()}")
        unique_tag_bytes = len(set(potential_tag))
        print(f"  Tag entropy: {unique_tag_bytes}/16 unique bytes")
        if unique_tag_bytes >= 12:
            print(f"  ✅ High entropy - could be authentication tag")
        else:
            print(f"  ❓ Low entropy - might not be auth tag")
    
    return analysis

def compare_multiple_frames(filename: str, max_frames: int = 3):
    """Compare frame structures to identify patterns"""
    
    print(f"\n🔄 COMPARING MULTIPLE FRAMES FOR PATTERNS")
    print("=" * 60)
    
    frames = []
    with open(filename, 'r') as f:
        for line_num, line in enumerate(f, 1):
            if len(frames) >= max_frames:
                break
            line = line.strip()
            if line:
                frames.append((line_num, line))
    
    # Show what varies between frames
    if len(frames) >= 2:
        frame1_bytes = bytes.fromhex(frames[0][1])
        frame2_bytes = bytes.fromhex(frames[1][1])
        
        min_len = min(len(frame1_bytes), len(frame2_bytes))
        
        print(f"\n📊 BYTE-BY-BYTE COMPARISON (Frames {frames[0][0]} vs {frames[1][0]}):")
        print("Pos | Frame1 | Frame2 | Same | Description")
        print("-" * 50)
        
        varying_positions = []
        
        for i in range(min_len):
            b1, b2 = frame1_bytes[i], frame2_bytes[i]
            same = "✅" if b1 == b2 else "❌"
            
            if b1 != b2:
                varying_positions.append(i)
            
            desc = ""
            if i == 0:
                desc = "HDLC Flag"
            elif 1 <= i <= 2:
                desc = "HDLC Address"
            elif i == 3:
                desc = "HDLC Control"
            elif 4 <= i <= 19:
                desc = "Header/System Info"
            elif 20 <= i <= 23:
                desc = "Possible Counter"
            else:
                desc = "Data/Encrypted"
            
            print(f"{i:3d} | 0x{b1:02x}   | 0x{b2:02x}   | {same}  | {desc}")
        
        print(f"\n🎯 VARYING POSITIONS: {varying_positions}")
        print(f"   These positions change between frames - likely counters or encrypted data")

def main():
    filename = "optimized_frames.log"
    
    # Analyze first frame in detail
    with open(filename, 'r') as f:
        first_line = f.readline().strip()
    
    if first_line:
        print("🎯 ANALYZING FIRST FRAME ACCORDING TO DLMS/COSEM STANDARDS")
        print("=" * 70)
        analysis = analyze_dlms_frame_structure(first_line)
        
        # Compare multiple frames
        compare_multiple_frames(filename, 3)
        
        print(f"\n💡 CONCLUSION ABOUT FRAME COUNTER:")
        print("The large jumps in 'frame counter' values suggest:")
        print("1. We might be reading the wrong bytes as frame counter")
        print("2. The counter might be a timestamp or sequence number")
        print("3. The meter might use a different incrementing scheme")
        print("4. Multiple meters or sessions might be involved")

if __name__ == "__main__":
    main()