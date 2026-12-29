#!/usr/bin/env python3

"""
Advanced frame analysis for Iskra AM550 - trying different approaches
"""

import binascii
from typing import Dict, List, Tuple, Any, Optional
from Crypto.Cipher import AES
from Crypto.Util import Counter

def analyze_frame_structure(frame_hex: str) -> None:
    """Analyze the basic structure of the frame"""
    
    print(f"\n🔍 FRAME STRUCTURE ANALYSIS: {frame_hex[:20]}...")
    
    frame_bytes = bytes.fromhex(frame_hex)
    print(f"Total frame length: {len(frame_bytes)} bytes")
    print(f"Frame hex: {frame_hex}")
    
    if len(frame_bytes) < 10:
        print("❌ Frame too short")
        return
    
    # HDLC structure analysis
    print(f"\n📋 HDLC Structure:")
    print(f"   Flag: 0x{frame_bytes[0]:02x}")
    print(f"   Security Control: 0x{frame_bytes[1]:02x}")
    print(f"   Frame Counter: {frame_bytes[2:6].hex()}")
    print(f"   Encrypted data: {frame_bytes[6:-2].hex()}")
    print(f"   FCS: {frame_bytes[-2:].hex()}")
    
    # Check if this is a segmented frame
    if frame_bytes[-3] == 0xFF:
        print(f"   🔗 Frame ends with FF - might be segmented!")
    
    # Try multiple decryption approaches
    try_multiple_decryption_approaches(frame_hex)

def try_multiple_decryption_approaches(frame_hex: str) -> None:
    """Try different decryption approaches"""
    
    frame_bytes = bytes.fromhex(frame_hex)
    security_control = frame_bytes[1]
    frame_counter = frame_bytes[2:6]
    ciphertext = frame_bytes[6:-2]
    
    encryption_key = bytes.fromhex("5913F89BDEDBF557D3A2C85442856C98")
    
    approaches = [
        ("Tom's Algorithm (ISKRAAM5)", b"ISKRAAM5", b'\x00\x00\x02'),
        ("Standard DLMS", b"ISKRAAM5", b'\x00\x00\x00'),
        ("Alternative System Title", b"ISK00550", b'\x00\x00\x02'),
        ("Minimal Nonce", frame_counter, b''),
        ("Extended Counter", frame_counter + b'\x00\x00', b'\x00\x02'),
    ]
    
    for approach_name, system_title, padding in approaches:
        print(f"\n🧪 TRYING: {approach_name}")
        
        try:
            # Construct nonce
            if len(system_title) == 8:
                nonce = system_title + frame_counter + bytes([security_control]) + padding
            else:
                nonce = system_title + bytes([security_control]) + padding
                
            print(f"   Nonce: {nonce.hex()}")
            print(f"   Nonce length: {len(nonce)} bytes")
            
            # Try different counter modes
            for counter_mode in ["128-bit from 1", "128-bit from 0", "64-bit from 1"]:
                try:
                    if counter_mode == "128-bit from 1":
                        ctr = Counter.new(128, initial_value=1)
                    elif counter_mode == "128-bit from 0":
                        ctr = Counter.new(128, initial_value=0)
                    else:  # 64-bit from 1
                        ctr = Counter.new(64, initial_value=1)
                    
                    cipher = AES.new(encryption_key, AES.MODE_CTR, counter=ctr)
                    decrypted = cipher.decrypt(ciphertext)
                    
                    print(f"   ✅ {counter_mode}: {decrypted.hex()}")
                    
                    # Look for recognizable patterns
                    analyze_decrypted_content(decrypted, approach_name, counter_mode)
                    
                except Exception as e:
                    print(f"   ❌ {counter_mode}: {e}")
                    
        except Exception as e:
            print(f"   ❌ {approach_name} failed: {e}")

def analyze_decrypted_content(decrypted: bytes, approach: str, counter_mode: str) -> None:
    """Analyze decrypted content for patterns"""
    
    hex_data = decrypted.hex()
    
    # Look for DLMS/COSEM start patterns
    patterns = {
        "COSEM PDU": ["c1", "c4", "c0"],  # Common COSEM PDU types
        "OBIS 1.8.0": ["01080000ff", "010800ff"],
        "OBIS 1.7.0": ["01070000ff", "010700ff"], 
        "Array start": ["01", "02"],  # Array/Structure
        "Data types": ["05", "06", "12", "16"],  # Common data types
        "ASCII text": None  # Will check separately
    }
    
    found_patterns = []
    
    for pattern_name, pattern_list in patterns.items():
        if pattern_name == "ASCII text":
            # Check for readable ASCII
            try:
                ascii_text = decrypted.decode('ascii', errors='ignore')
                if len(ascii_text) > 5 and ascii_text.isprintable():
                    found_patterns.append(f"ASCII: '{ascii_text[:20]}...'")
            except:
                pass
        else:
            for pattern in pattern_list:
                if pattern in hex_data:
                    pos = hex_data.find(pattern)
                    found_patterns.append(f"{pattern_name}: {pattern} at pos {pos}")
    
    if found_patterns:
        print(f"      🎯 Found patterns: {', '.join(found_patterns)}")
    
    # Look for potential values near our targets
    try:
        # Check for 16384 (0x4000) and variations
        if "4000" in hex_data:
            print(f"      🎯 Found 0x4000 (16384) in data!")
        if "40" in hex_data and "00" in hex_data:
            print(f"      💡 Found 0x40 and 0x00 separately")
            
        # Check for 0.12 as various encodings
        # 0.12 as IEEE 754 float32: 0x3df5c28f
        if "3df5c28f" in hex_data:
            print(f"      🎯 Found 0.12 as float32!")
        
        # Check for scaled integers (0.12 * 1000 = 120 = 0x78)
        if "78" in hex_data or "0078" in hex_data:
            print(f"      💡 Found potential scaled 0.12 (120)")
            
    except Exception as e:
        print(f"      ⚠️  Pattern analysis error: {e}")

def try_combined_frames() -> None:
    """Try combining frames that might be segmented"""
    
    print(f"\n🔗 TRYING FRAME COMBINATION")
    
    test_frames = [
        "96aa955737ab678a79a25a61dbd5b3ea67d2242b8627d2959b653af05440b345e3386cc5b04e5451a011b72038cf4492f5d304a2cd92caa58c932e2c",
        "96b220abe2e6f470b09c8a18a46d3da74ee745dfbbd24b845455132aba6133ca9328cc833ab7964b65b35ece721e882dc42d9cec3537d04cf9a15b",
        "96bae64d625626667b0cb676fbdacb45713f62236aa8f43966d6b62166b88da5925429f225e75bf26b330f0a71a0d4a34c6d3a214491236c1a79ab"
    ]
    
    # Check if any frames end with FF (segmentation indicator)
    for i, frame in enumerate(test_frames):
        frame_bytes = bytes.fromhex(frame)
        if len(frame_bytes) > 3 and frame_bytes[-3] == 0xFF:
            print(f"   Frame {i+1} ends with FF - might be segmented")
            
            # Try combining with next frame
            if i + 1 < len(test_frames):
                combined_hex = frame + test_frames[i+1]
                print(f"   🔗 Trying combined frames {i+1} + {i+2}")
                try_multiple_decryption_approaches(combined_hex)

if __name__ == "__main__":
    # Test frames
    test_frames = [
        "96aa955737ab678a79a25a61dbd5b3ea67d2242b8627d2959b653af05440b345e3386cc5b04e5451a011b72038cf4492f5d304a2cd92caa58c932e2c",
        "96b220abe2e6f470b09c8a18a46d3da74ee745dfbbd24b845455132aba6133ca9328cc833ab7964b65b35ece721e882dc42d9cec3537d04cf9a15b",
        "96bae64d625626667b0cb676fbdacb45713f62236aa8f43966d6b62166b88da5925429f225e75bf26b330f0a71a0d4a34c6d3a214491236c1a79ab"
    ]
    
    print("🚀 ADVANCED ISKRA AM550 FRAME ANALYSIS")
    print("=" * 60)
    
    for i, frame in enumerate(test_frames, 1):
        print(f"\n{'='*20} FRAME {i} {'='*20}")
        analyze_frame_structure(frame)
    
    # Try frame combinations
    try_combined_frames()