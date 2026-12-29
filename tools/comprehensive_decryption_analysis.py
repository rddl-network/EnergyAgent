#!/usr/bin/env python3

"""
Deep dive analysis of frame structure - checking if we have the right decryption approach
"""

import binascii
from typing import Dict, List, Tuple, Any, Optional
from Crypto.Cipher import AES
from Crypto.Util import Counter
import struct

def hex_dump(data: bytes, width: int = 16) -> str:
    """Create a hex dump of data"""
    lines = []
    for i in range(0, len(data), width):
        chunk = data[i:i+width]
        hex_part = ' '.join(f'{b:02x}' for b in chunk)
        ascii_part = ''.join(chr(b) if 32 <= b < 127 else '.' for b in chunk)
        lines.append(f'{i:04x}: {hex_part:<{width*3}} {ascii_part}')
    return '\n'.join(lines)

def try_all_decryption_approaches(frame_hex: str, encryption_key: str) -> None:
    """Try different decryption approaches systematically"""
    
    frame_hex_clean = frame_hex.replace(' ', '')
    frame_bytes = bytes.fromhex(frame_hex_clean)
    key = bytes.fromhex(encryption_key)
    
    print(f"Frame length: {len(frame_bytes)} bytes")
    print(f"Raw frame: {frame_hex_clean}")
    print(f"\nFrame structure:")
    print(hex_dump(frame_bytes))
    
    # Try different interpretations of the frame structure
    interpretations = [
        {
            'name': 'Current interpretation',
            'frame_counter_pos': 12,
            'frame_counter_len': 4,
            'security_control_pos': 16,
            'data_start': 19,
            'data_end': -1
        },
        {
            'name': 'Alternative 1: FC at pos 17',
            'frame_counter_pos': 17,
            'frame_counter_len': 4,
            'security_control_pos': 16,
            'data_start': 21,
            'data_end': -1
        },
        {
            'name': 'Alternative 2: FC at pos 14',
            'frame_counter_pos': 14,
            'frame_counter_len': 4,
            'security_control_pos': 18,
            'data_start': 19,
            'data_end': -1
        }
    ]
    
    system_titles = [
        b"ISKRAAM5",
        b"ISK00550", 
        b"ISKRA550",
        b"", # No system title
    ]
    
    security_suites = [
        b'\x00\x00\x02',
        b'\x00\x00\x00',
        b'\x00\x02',
        b'\x02',
        b''
    ]
    
    for interp in interpretations:
        print(f"\n{'='*60}")
        print(f"TRYING: {interp['name']}")
        print(f"{'='*60}")
        
        try:
            frame_counter = frame_bytes[interp['frame_counter_pos']:interp['frame_counter_pos']+interp['frame_counter_len']]
            security_control = frame_bytes[interp['security_control_pos']]
            ciphertext = frame_bytes[interp['data_start']:interp['data_end']]
            
            print(f"Frame Counter: {frame_counter.hex()}")
            print(f"Security Control: 0x{security_control:02x}")
            print(f"Ciphertext length: {len(ciphertext)} bytes")
            
            for system_title in system_titles:
                for security_suite in security_suites:
                    
                    # Construct nonce
                    if system_title:
                        nonce = system_title + frame_counter + bytes([security_control]) + security_suite
                    else:
                        nonce = frame_counter + bytes([security_control]) + security_suite
                    
                    # Skip if nonce is too short or too long
                    if len(nonce) < 8 or len(nonce) > 16:
                        continue
                        
                    # Try different counter modes
                    for initial_value in [0, 1]:
                        for counter_size in [64, 128]:
                            try:
                                ctr = Counter.new(counter_size, initial_value=initial_value)
                                cipher = AES.new(key, AES.MODE_CTR, counter=ctr)
                                decrypted = cipher.decrypt(ciphertext)
                                
                                # Check if this looks like valid data
                                score = analyze_decryption_quality(decrypted)
                                
                                if score > 0.3:  # Threshold for "interesting" results
                                    sys_title_str = system_title.decode('ascii') if system_title else 'None'
                                    print(f"\n🎯 PROMISING RESULT (score: {score:.2f}):")
                                    print(f"   System Title: {sys_title_str}")
                                    print(f"   Security Suite: {security_suite.hex()}")
                                    print(f"   Nonce: {nonce.hex()} ({len(nonce)} bytes)")
                                    print(f"   Counter: {counter_size}-bit, initial={initial_value}")
                                    print(f"   Decrypted: {decrypted.hex()}")
                                    print(f"   Hex dump:")
                                    print('   ' + '\n   '.join(hex_dump(decrypted).split('\n')))
                                    
                                    # Look for specific patterns
                                    analyze_for_patterns(decrypted)
                                    
                            except Exception as e:
                                continue
                                
        except Exception as e:
            print(f"Error with interpretation: {e}")

def analyze_decryption_quality(data: bytes) -> float:
    """Analyze how likely this decryption is to be correct"""
    if len(data) == 0:
        return 0.0
        
    score = 0.0
    
    # Check for ASCII printability
    printable_count = sum(1 for b in data if 32 <= b <= 126)
    ascii_ratio = printable_count / len(data)
    score += ascii_ratio * 0.3
    
    # Check for common DLMS/COSEM patterns
    hex_data = data.hex().lower()
    
    cosem_patterns = ['c0', 'c1', 'c4', 'c5']  # COSEM PDU types
    for pattern in cosem_patterns:
        if pattern in hex_data:
            score += 0.2
            
    obis_patterns = ['010800', '010700', '020800']  # Common OBIS codes
    for pattern in obis_patterns:
        if pattern in hex_data:
            score += 0.3
            
    # Check for data type indicators
    dlms_types = ['05', '06', '12', '16', '09', '0a']
    for dtype in dlms_types:
        if dtype in hex_data:
            score += 0.1
    
    # Check for null bytes (too many suggests wrong decryption)
    null_ratio = data.count(0) / len(data)
    if null_ratio > 0.5:
        score -= 0.2
        
    # Check for repeated patterns (might indicate wrong key/nonce)
    if len(set(data)) < len(data) * 0.3:  # Too few unique bytes
        score -= 0.1
        
    return max(0.0, min(1.0, score))

def analyze_for_patterns(data: bytes) -> None:
    """Look for specific patterns in the decrypted data"""
    hex_data = data.hex().lower()
    
    patterns_found = []
    
    # COSEM PDU patterns
    cosem_patterns = {
        'c0': 'Get-Request',
        'c1': 'Get-Response', 
        'c4': 'Set-Request',
        'c5': 'Set-Response'
    }
    
    for pattern, meaning in cosem_patterns.items():
        if pattern in hex_data:
            pos = hex_data.find(pattern)
            patterns_found.append(f"COSEM {meaning} (0x{pattern.upper()}) at position {pos//2}")
            
    # OBIS code patterns
    obis_patterns = {
        '010800': 'Active Energy Import (1.8.0)',
        '010700': 'Active Power Import (1.7.0)',
        '020800': 'Active Energy Export (2.8.0)', 
        '960100': 'Serial Number (96.1.0)',
        '960101': 'Device ID (96.1.1)'
    }
    
    for pattern, meaning in obis_patterns.items():
        if pattern in hex_data:
            pos = hex_data.find(pattern)
            patterns_found.append(f"OBIS {meaning} at position {pos//2}")
            
    # Data type patterns
    data_types = {
        '05': 'INT32',
        '06': 'UINT32',
        '12': 'INT16', 
        '16': 'UINT16',
        '09': 'OCTET_STRING',
        '0a': 'VISIBLE_STRING'
    }
    
    for pattern, meaning in data_types.items():
        if pattern in hex_data:
            pos = hex_data.find(pattern)
            patterns_found.append(f"DLMS {meaning} at position {pos//2}")
            
    if patterns_found:
        print(f"   🔍 Patterns found:")
        for pattern in patterns_found[:5]:  # Show first 5
            print(f"      • {pattern}")
    
    # Look for potential energy values
    energy_candidates = []
    for i in range(0, len(data) - 1, 2):
        try:
            # Big endian 16-bit
            value = struct.unpack('>H', data[i:i+2])[0]
            if 16000 <= value <= 17000:  # Broader range
                energy_candidates.append(f"{value} (uint16_be) at byte {i}")
                
            # Little endian 16-bit
            value = struct.unpack('<H', data[i:i+2])[0]
            if 16000 <= value <= 17000:
                energy_candidates.append(f"{value} (uint16_le) at byte {i}")
        except:
            pass
            
    # Check 32-bit values
    for i in range(0, len(data) - 3, 4):
        try:
            value = struct.unpack('>I', data[i:i+4])[0]
            for scale in [1, 10, 100, 1000]:
                scaled = value / scale
                if 16000 <= scaled <= 17000:
                    energy_candidates.append(f"{scaled:.1f} (uint32_be/scale{scale}) at byte {i}")
                    break
        except:
            pass
            
    if energy_candidates:
        print(f"   ⚡ Energy value candidates:")
        for candidate in energy_candidates[:3]:  # Show first 3
            print(f"      • {candidate}")

def main():
    encryption_key = "5913F89BDEDBF557D3A2C85442856C98"
    
    print("🔬 COMPREHENSIVE DECRYPTION ANALYSIS")
    print("=" * 60)
    
    # Try first frame with all approaches
    with open('optimized_frames.log', 'r') as f:
        first_line = f.readline().strip()
        if first_line:
            try_all_decryption_approaches(first_line, encryption_key)

if __name__ == "__main__":
    main()