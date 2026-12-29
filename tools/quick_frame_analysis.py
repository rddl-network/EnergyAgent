#!/usr/bin/env python3

"""
Quick analysis of first few frames to understand the structure
"""

import binascii
from typing import Dict, List, Tuple, Any, Optional
from Crypto.Cipher import AES
from Crypto.Util import Counter
import struct

def analyze_frame(frame_hex: str, encryption_key: str, frame_num: int):
    """Analyze a single frame"""
    print(f"\n{'='*60}")
    print(f"FRAME {frame_num}")
    print(f"{'='*60}")
    
    # Remove spaces and convert to bytes
    frame_hex_clean = frame_hex.replace(' ', '')
    frame_bytes = bytes.fromhex(frame_hex_clean)
    
    print(f"Length: {len(frame_bytes)} bytes")
    print(f"Raw: {frame_hex_clean}")
    
    # Parse HDLC structure
    print(f"\n📋 HDLC Structure:")
    print(f"   Flag: 0x{frame_bytes[0]:02x}")
    print(f"   Frame Format: {frame_bytes[1:4].hex()}")
    print(f"   Destination: {frame_bytes[4:12].hex()}")
    print(f"   Frame Counter: {frame_bytes[12:16].hex()}")
    print(f"   Security Control: 0x{frame_bytes[16]:02x}")
    print(f"   Source: 0x{frame_bytes[17]:02x}")
    print(f"   Control: 0x{frame_bytes[18]:02x}")
    print(f"   Encrypted Data: {len(frame_bytes[19:-1])} bytes")
    print(f"   FCS: {frame_bytes[-1:].hex()}")
    
    # Try decryption
    print(f"\n🔓 DECRYPTION ATTEMPTS:")
    key = bytes.fromhex(encryption_key)
    frame_counter = frame_bytes[12:16]
    security_control = frame_bytes[16]
    ciphertext = frame_bytes[19:-1]
    
    # Tom's algorithm approach
    system_title = b"ISKRAAM5"
    nonce = system_title + frame_counter + bytes([security_control]) + b'\x00\x00\x02'
    
    print(f"   System Title: {system_title}")
    print(f"   Frame Counter: {frame_counter.hex()}")
    print(f"   Security Control: 0x{security_control:02x}")
    print(f"   Nonce: {nonce.hex()} ({len(nonce)} bytes)")
    
    # Try CTR mode
    try:
        ctr = Counter.new(128, initial_value=1)
        cipher = AES.new(key, AES.MODE_CTR, counter=ctr)
        decrypted = cipher.decrypt(ciphertext)
        
        print(f"\n✅ CTR Decryption SUCCESS:")
        print(f"   Decrypted: {decrypted.hex()}")
        print(f"   Length: {len(decrypted)} bytes")
        
        # Look for patterns
        hex_data = decrypted.hex().lower()
        
        # Check for DLMS/COSEM patterns
        patterns_found = []
        if 'c1' in hex_data: patterns_found.append(f"COSEM Get-Response (C1) at {hex_data.find('c1')}")
        if 'c0' in hex_data: patterns_found.append(f"COSEM Get-Request (C0) at {hex_data.find('c0')}")
        if 'c4' in hex_data: patterns_found.append(f"COSEM Set-Request (C4) at {hex_data.find('c4')}")
        if '010800' in hex_data: patterns_found.append(f"OBIS 1.8.0 (Energy+) at {hex_data.find('010800')}")
        if '010700' in hex_data: patterns_found.append(f"OBIS 1.7.0 (Power+) at {hex_data.find('010700')}")
        
        if patterns_found:
            print(f"   🎯 DLMS/COSEM Patterns:")
            for pattern in patterns_found:
                print(f"      • {pattern}")
        
        # Look for potential energy values around 16300-16500
        potential_values = []
        for i in range(0, len(decrypted) - 1, 2):
            try:
                # Try big-endian 16-bit
                value = struct.unpack('>H', decrypted[i:i+2])[0]
                if 16300 <= value <= 16500:
                    potential_values.append(f"{value} (uint16_be) at byte {i}")
                
                # Try little-endian 16-bit  
                value = struct.unpack('<H', decrypted[i:i+2])[0]
                if 16300 <= value <= 16500:
                    potential_values.append(f"{value} (uint16_le) at byte {i}")
            except:
                pass
                
        # Check 32-bit values scaled by 1000
        for i in range(0, len(decrypted) - 3, 4):
            try:
                value = struct.unpack('>I', decrypted[i:i+4])[0]
                if 16300000 <= value <= 16500000:  # Scaled by 1000
                    potential_values.append(f"{value/1000:.1f} kWh (uint32_be/1000) at byte {i}")
                    
                value = struct.unpack('<I', decrypted[i:i+4])[0]
                if 16300000 <= value <= 16500000:  # Scaled by 1000
                    potential_values.append(f"{value/1000:.1f} kWh (uint32_le/1000) at byte {i}")
            except:
                pass
        
        if potential_values:
            print(f"   💡 Potential Energy Values (16.3-16.5k range):")
            for value in potential_values:
                print(f"      • {value}")
                
        # Try to decode as ASCII
        try:
            ascii_text = decrypted.decode('ascii', errors='ignore')
            printable_ratio = sum(1 for c in ascii_text if c.isprintable()) / len(ascii_text)
            if printable_ratio > 0.5:
                print(f"   📝 ASCII Content ({printable_ratio:.1%} printable): '{ascii_text[:50]}...'")
        except:
            pass
            
    except Exception as e:
        print(f"   ❌ CTR Decryption failed: {e}")

def main():
    encryption_key = "5913F89BDEDBF557D3A2C85442856C98"
    
    print("🚀 QUICK ISKRA AM550 FRAME ANALYSIS")
    print("=" * 60)
    print(f"🔑 Customer Key: {encryption_key}")
    
    # Read and analyze first 3 frames
    with open('optimized_frames.log', 'r') as f:
        for i, line in enumerate(f):
            if i >= 3:  # Only analyze first 3 frames
                break
            if line.strip():
                analyze_frame(line.strip(), encryption_key, i + 1)

if __name__ == "__main__":
    main()