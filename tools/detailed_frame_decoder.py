#!/usr/bin/env python3

"""
Detailed decoder showing exactly what data is extracted from each frame
"""

import binascii
from typing import Dict, List, Tuple, Any, Optional
from Crypto.Cipher import AES
from Crypto.Util import Counter
import struct
from datetime import datetime

def decode_frame_detailed(frame_hex: str, encryption_key: str) -> Optional[Dict]:
    """Decode frame and show detailed breakdown of extracted data"""
    
    try:
        frame_hex_clean = frame_hex.replace(' ', '')
        frame_bytes = bytes.fromhex(frame_hex_clean)
        
        if len(frame_bytes) < 23:
            return None
            
        key = bytes.fromhex(encryption_key)
        
        # Frame structure we determined:
        # Bytes 0-19: HDLC header (constant)
        # Bytes 20-21: Frame counter (2 bytes, varies)
        # Bytes 22+: AES-CTR encrypted data
        
        hdlc_header = frame_bytes[:20]
        frame_counter = frame_bytes[20:22]
        ciphertext = frame_bytes[22:]
        
        # AES-CTR decryption
        system_title = b"ISKRAAM5"
        nonce = system_title + frame_counter + b'\x30\x00\x00\x02'
        
        ctr = Counter.new(128, initial_value=1)
        cipher = AES.new(key, AES.MODE_CTR, counter=ctr)
        decrypted = cipher.decrypt(ciphertext)
        
        frame_counter_int = struct.unpack('>H', frame_counter)[0]
        
        return {
            'hdlc_header': hdlc_header.hex(),
            'frame_counter_hex': frame_counter.hex(),
            'frame_counter_int': frame_counter_int,
            'ciphertext': ciphertext.hex(),
            'decrypted_raw': decrypted,
            'decrypted_hex': decrypted.hex(),
            'nonce': nonce.hex(),
            'frame_length': len(frame_bytes)
        }
        
    except Exception as e:
        return None

def analyze_decrypted_content(decrypted: bytes) -> Dict:
    """Analyze the decrypted content in detail"""
    
    results = {
        'hex_dump': [],
        'energy_values': [],
        'timestamps': [],
        'ascii_strings': [],
        'obis_patterns': [],
        'data_structures': []
    }
    
    # Create hex dump with ASCII
    hex_data = decrypted.hex()
    for i in range(0, len(decrypted), 16):
        line_bytes = decrypted[i:i+16]
        hex_part = ' '.join(f'{b:02x}' for b in line_bytes)
        ascii_part = ''.join(chr(b) if 32 <= b <= 126 else '.' for b in line_bytes)
        results['hex_dump'].append({
            'offset': f'{i:04x}',
            'hex': f'{hex_part:<47}',
            'ascii': ascii_part
        })
    
    # Look for energy values (our target range 16000-17000)
    for pos in range(len(decrypted) - 1):
        try:
            # 16-bit big-endian
            val16_be = struct.unpack('>H', decrypted[pos:pos+2])[0]
            if 16000 <= val16_be <= 17000:
                results['energy_values'].append({
                    'position': pos,
                    'value': val16_be,
                    'encoding': '16-bit BE',
                    'hex': decrypted[pos:pos+2].hex(),
                    'context_before': decrypted[max(0, pos-3):pos].hex(),
                    'context_after': decrypted[pos+2:pos+5].hex()
                })
            
            # 16-bit little-endian
            val16_le = struct.unpack('<H', decrypted[pos:pos+2])[0]
            if 16000 <= val16_le <= 17000:
                results['energy_values'].append({
                    'position': pos,
                    'value': val16_le,
                    'encoding': '16-bit LE',
                    'hex': decrypted[pos:pos+2].hex(),
                    'context_before': decrypted[max(0, pos-3):pos].hex(),
                    'context_after': decrypted[pos+2:pos+5].hex()
                })
        except:
            pass
        
        # 32-bit values
        if pos < len(decrypted) - 3:
            try:
                val32_be = struct.unpack('>I', decrypted[pos:pos+4])[0]
                if 16000 <= val32_be <= 17000:
                    results['energy_values'].append({
                        'position': pos,
                        'value': val32_be,
                        'encoding': '32-bit BE',
                        'hex': decrypted[pos:pos+4].hex(),
                        'context_before': decrypted[max(0, pos-3):pos].hex(),
                        'context_after': decrypted[pos+4:pos+7].hex()
                    })
            except:
                pass
    
    # Look for Unix timestamps
    current_time = datetime.now().timestamp()
    for pos in range(len(decrypted) - 3):
        try:
            # Big-endian Unix timestamp  
            timestamp = struct.unpack('>I', decrypted[pos:pos+4])[0]
            if 1600000000 <= timestamp <= current_time + 86400:
                dt = datetime.fromtimestamp(timestamp)
                results['timestamps'].append({
                    'position': pos,
                    'timestamp': timestamp,
                    'datetime': dt.strftime('%Y-%m-%d %H:%M:%S'),
                    'encoding': '32-bit BE Unix',
                    'hex': decrypted[pos:pos+4].hex(),
                    'context_before': decrypted[max(0, pos-3):pos].hex(),
                    'context_after': decrypted[pos+4:pos+7].hex()
                })
            
            # Little-endian Unix timestamp
            timestamp_le = struct.unpack('<I', decrypted[pos:pos+4])[0]
            if 1600000000 <= timestamp_le <= current_time + 86400:
                dt = datetime.fromtimestamp(timestamp_le)
                results['timestamps'].append({
                    'position': pos,
                    'timestamp': timestamp_le,
                    'datetime': dt.strftime('%Y-%m-%d %H:%M:%S'),
                    'encoding': '32-bit LE Unix',
                    'hex': decrypted[pos:pos+4].hex(),
                    'context_before': decrypted[max(0, pos-3):pos].hex(),
                    'context_after': decrypted[pos+4:pos+7].hex()
                })
        except:
            pass
    
    # Look for ASCII strings
    current_string = ""
    start_pos = 0
    for pos, byte in enumerate(decrypted):
        if 32 <= byte <= 126:  # Printable ASCII
            if not current_string:
                start_pos = pos
            current_string += chr(byte)
        else:
            if len(current_string) >= 4:  # Only strings of 4+ chars
                results['ascii_strings'].append({
                    'position': start_pos,
                    'string': current_string,
                    'length': len(current_string)
                })
            current_string = ""
    
    # Check final string
    if len(current_string) >= 4:
        results['ascii_strings'].append({
            'position': start_pos,
            'string': current_string,
            'length': len(current_string)
        })
    
    # Look for OBIS code patterns
    obis_patterns = {
        '1.8.0': '01080000ff',
        '1.7.0': '01070000ff',
        '1.8.1': '01080100ff',
        '1.8.2': '01080200ff',
        '2.8.0': '02080000ff'
    }
    
    for obis_name, pattern in obis_patterns.items():
        pos = hex_data.find(pattern)
        if pos >= 0:
            byte_pos = pos // 2
            results['obis_patterns'].append({
                'obis': obis_name,
                'position': byte_pos,
                'pattern': pattern,
                'context': hex_data[max(0, pos-6):pos+len(pattern)+6]
            })
    
    return results

def show_decoded_frames(filename: str, encryption_key: str, max_frames: int = 10):
    """Show detailed decoding of frames"""
    
    print("🔍 DETAILED FRAME DECODING")
    print("=" * 80)
    
    frames_decoded = 0
    
    with open(filename, 'r') as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            
            if frames_decoded >= max_frames:
                break
                
            decoded = decode_frame_detailed(line, encryption_key)
            if not decoded:
                continue
                
            analysis = analyze_decrypted_content(decoded['decrypted_raw'])
            
            print(f"\n{'='*20} FRAME {line_num} (Line {line_num}) {'='*20}")
            print(f"Frame Counter: {decoded['frame_counter_int']} (0x{decoded['frame_counter_hex']})")
            print(f"Frame Length: {decoded['frame_length']} bytes")
            print(f"Encrypted Data Length: {len(decoded['decrypted_raw'])} bytes")
            
            # Show hex dump
            print(f"\n📄 HEX DUMP OF DECRYPTED DATA:")
            for line_info in analysis['hex_dump']:
                print(f"  {line_info['offset']}: {line_info['hex']} |{line_info['ascii']}|")
            
            # Show energy values
            if analysis['energy_values']:
                print(f"\n⚡ ENERGY VALUES FOUND:")
                for energy in analysis['energy_values']:
                    print(f"  Position 0x{energy['position']:02x}: {energy['value']} kWh ({energy['encoding']})")
                    print(f"    Context: ...{energy['context_before']} [{energy['hex']}] {energy['context_after']}...")
            
            # Show timestamps
            if analysis['timestamps']:
                print(f"\n📅 TIMESTAMPS FOUND:")
                for ts in analysis['timestamps']:
                    print(f"  Position 0x{ts['position']:02x}: {ts['datetime']} ({ts['encoding']})")
                    print(f"    Context: ...{ts['context_before']} [{ts['hex']}] {ts['context_after']}...")
            
            # Show ASCII strings
            if analysis['ascii_strings']:
                print(f"\n📝 ASCII STRINGS:")
                for ascii_str in analysis['ascii_strings']:
                    print(f"  Position 0x{ascii_str['position']:02x}: '{ascii_str['string']}'")
            
            # Show OBIS patterns
            if analysis['obis_patterns']:
                print(f"\n🏷️  OBIS CODES:")
                for obis in analysis['obis_patterns']:
                    print(f"  {obis['obis']} at position 0x{obis['position']:02x}: {obis['pattern']}")
                    print(f"    Context: {obis['context']}")
            
            frames_decoded += 1
    
    print(f"\n📊 DECODED {frames_decoded} FRAMES")

def main():
    encryption_key = "5913F89BDEDBF557D3A2C85442856C98"
    filename = "optimized_frames.log"
    
    print("What would you like to see?")
    print("1. First 5 frames in detail")
    print("2. First 10 frames in detail") 
    print("3. All frames (summary)")
    
    # For now, let's show first 5 frames in detail
    show_decoded_frames(filename, encryption_key, max_frames=5)

if __name__ == "__main__":
    main()