#!/usr/bin/env python3

"""
COSEM PDU analyzer for decrypted DLMS frames
"""

import binascii
from typing import Dict, List, Tuple, Any, Optional
from Crypto.Cipher import AES
from Crypto.Util import Counter
import struct

def parse_cosem_pdu(data: bytes) -> Dict:
    """Parse COSEM PDU structure"""
    analysis = {
        'pdu_type': None,
        'invoke_id': None,
        'service': None,
        'data_objects': [],
        'obis_codes': [],
        'values': [],
        'errors': []
    }
    
    if len(data) < 2:
        analysis['errors'].append("PDU too short")
        return analysis
    
    try:
        # First byte often indicates PDU type
        pdu_type = data[0]
        analysis['pdu_type'] = f"0x{pdu_type:02x}"
        
        if pdu_type == 0xC1:  # Get-Response
            analysis['service'] = 'Get-Response'
            if len(data) > 1:
                analysis['invoke_id'] = data[1]
                
                # Look for data starting from byte 2
                pos = 2
                while pos < len(data) - 4:  # Need at least 4 bytes for analysis
                    # Look for OBIS codes (pattern: 01 08 00 xx xx FF)
                    if (data[pos] == 0x01 and pos + 5 < len(data) and 
                        data[pos + 5] == 0xFF):
                        
                        obis_code = data[pos:pos+6]
                        analysis['obis_codes'].append({
                            'code': obis_code.hex(),
                            'position': pos,
                            'interpretation': interpret_obis_code(obis_code)
                        })
                        
                        # Look for value after OBIS code
                        value_pos = pos + 6
                        if value_pos < len(data):
                            value_info = extract_value_at_position(data, value_pos)
                            if value_info:
                                analysis['values'].append({
                                    'obis_code': obis_code.hex(),
                                    'position': value_pos,
                                    **value_info
                                })
                        
                        pos += 6
                    else:
                        pos += 1
                        
        elif pdu_type == 0xC0:  # Get-Request
            analysis['service'] = 'Get-Request'
            
        elif pdu_type == 0xC4:  # Set-Request
            analysis['service'] = 'Set-Request'
            
    except Exception as e:
        analysis['errors'].append(f"Parsing error: {str(e)}")
    
    return analysis

def interpret_obis_code(obis: bytes) -> str:
    """Interpret OBIS code meaning"""
    if len(obis) != 6:
        return "Invalid OBIS code"
        
    a, b, c, d, e, f = obis
    
    # Common OBIS codes for energy meters
    obis_meanings = {
        (1, 8, 0): "Active Energy Import (+)",
        (1, 7, 0): "Active Power Import (+)",
        (2, 8, 0): "Active Energy Export (-)",
        (2, 7, 0): "Active Power Export (-)",
        (3, 8, 0): "Reactive Energy Import (+)",
        (4, 8, 0): "Reactive Energy Export (-)",
        (96, 1, 0): "Serial Number",
        (96, 1, 1): "Device ID",
        (1, 0, 0): "Clock/Time",
    }
    
    key = (a, b, c)
    base_meaning = obis_meanings.get(key, f"Unknown ({a}.{b}.{c})")
    
    # Add rate and phase information
    rate_info = f" Rate {d}" if d > 0 else ""
    phase_info = f" Phase {e}" if e > 0 else ""
    
    return f"{base_meaning}{rate_info}{phase_info}"

def extract_value_at_position(data: bytes, pos: int) -> Optional[Dict]:
    """Extract value from DLMS data at given position"""
    if pos >= len(data):
        return None
        
    # DLMS data type indicators
    data_type = data[pos]
    
    try:
        if data_type == 0x05:  # INT32
            if pos + 4 < len(data):
                value = struct.unpack('>I', data[pos+1:pos+5])[0]
                return {'type': 'INT32', 'value': value, 'size': 5}
                
        elif data_type == 0x06:  # UINT32  
            if pos + 4 < len(data):
                value = struct.unpack('>I', data[pos+1:pos+5])[0]
                return {'type': 'UINT32', 'value': value, 'size': 5}
                
        elif data_type == 0x12:  # INT16
            if pos + 2 < len(data):
                value = struct.unpack('>H', data[pos+1:pos+3])[0]
                return {'type': 'INT16', 'value': value, 'size': 3}
                
        elif data_type == 0x16:  # UINT16
            if pos + 2 < len(data):
                value = struct.unpack('>H', data[pos+1:pos+3])[0]
                return {'type': 'UINT16', 'value': value, 'size': 3}
                
        elif data_type == 0x09:  # OCTET STRING
            if pos + 1 < len(data):
                length = data[pos + 1]
                if pos + 2 + length <= len(data):
                    value = data[pos+2:pos+2+length]
                    return {'type': 'OCTET_STRING', 'value': value.hex(), 'size': 2 + length}
                    
        elif data_type == 0x0A:  # VISIBLE STRING
            if pos + 1 < len(data):
                length = data[pos + 1]
                if pos + 2 + length <= len(data):
                    value = data[pos+2:pos+2+length].decode('ascii', errors='ignore')
                    return {'type': 'VISIBLE_STRING', 'value': value, 'size': 2 + length}
                    
    except Exception:
        pass
        
    return None

def find_energy_values_in_data(data: bytes, target_range=(16300, 16500)) -> List[Dict]:
    """Find potential energy values in the target range"""
    values = []
    
    # Search for various encodings of values in our target range
    for i in range(len(data) - 1):
        try:
            # 16-bit big endian
            if i + 1 < len(data):
                value = struct.unpack('>H', data[i:i+2])[0]
                if target_range[0] <= value <= target_range[1]:
                    values.append({
                        'position': i,
                        'value': value,
                        'encoding': 'uint16_be',
                        'bytes': data[i:i+2].hex(),
                        'likely_energy': True
                    })
                    
            # 16-bit little endian
            if i + 1 < len(data):
                value = struct.unpack('<H', data[i:i+2])[0]
                if target_range[0] <= value <= target_range[1]:
                    values.append({
                        'position': i, 
                        'value': value,
                        'encoding': 'uint16_le',
                        'bytes': data[i:i+2].hex(),
                        'likely_energy': True
                    })
                    
        except:
            pass
            
    # Search for 32-bit values (could be scaled)
    for i in range(len(data) - 3):
        try:
            # 32-bit big endian
            if i + 3 < len(data):
                value = struct.unpack('>I', data[i:i+4])[0]
                # Check if scaled by 1000, 100, or 10
                for scale in [1000, 100, 10, 1]:
                    scaled_value = value / scale
                    if target_range[0] <= scaled_value <= target_range[1]:
                        values.append({
                            'position': i,
                            'raw_value': value,
                            'value': scaled_value,
                            'scale': scale,
                            'encoding': f'uint32_be_scale{scale}',
                            'bytes': data[i:i+4].hex(),
                            'likely_energy': scale >= 100  # More likely if scaled
                        })
                        break
                        
        except:
            pass
            
    return values

def analyze_decrypted_frame(frame_hex: str, encryption_key: str, frame_num: int):
    """Analyze a decrypted frame for COSEM content"""
    print(f"\n{'='*80}")
    print(f"DETAILED COSEM ANALYSIS - FRAME {frame_num}")
    print(f"{'='*80}")
    
    # Decrypt frame
    frame_hex_clean = frame_hex.replace(' ', '')
    frame_bytes = bytes.fromhex(frame_hex_clean)
    
    key = bytes.fromhex(encryption_key)
    frame_counter = frame_bytes[12:16]
    security_control = frame_bytes[16]
    ciphertext = frame_bytes[19:-1]
    
    system_title = b"ISKRAAM5"
    nonce = system_title + frame_counter + bytes([security_control]) + b'\x00\x00\x02'
    
    ctr = Counter.new(128, initial_value=1)
    cipher = AES.new(key, AES.MODE_CTR, counter=ctr)
    decrypted = cipher.decrypt(ciphertext)
    
    print(f"Frame Counter: {frame_counter.hex()}")
    print(f"Decrypted ({len(decrypted)} bytes): {decrypted.hex()}")
    
    # Parse COSEM PDU
    cosem_analysis = parse_cosem_pdu(decrypted)
    
    print(f"\n📋 COSEM PDU Analysis:")
    print(f"   PDU Type: {cosem_analysis['pdu_type']}")
    print(f"   Service: {cosem_analysis['service']}")
    if cosem_analysis['invoke_id'] is not None:
        print(f"   Invoke ID: 0x{cosem_analysis['invoke_id']:02x}")
    
    if cosem_analysis['obis_codes']:
        print(f"\n🎯 OBIS Codes Found:")
        for obis in cosem_analysis['obis_codes']:
            print(f"   • {obis['code']} at pos {obis['position']}: {obis['interpretation']}")
            
    if cosem_analysis['values']:
        print(f"\n💾 Associated Values:")
        for value in cosem_analysis['values']:
            print(f"   • OBIS {value['obis_code']}: {value['value']} ({value['type']}) at pos {value['position']}")
    
    # Look for energy values in target range
    energy_values = find_energy_values_in_data(decrypted, (16300, 16500))
    
    if energy_values:
        print(f"\n⚡ POTENTIAL ENERGY VALUES (16.3k-16.5k range):")
        for val in energy_values:
            likelihood = "🔥 VERY LIKELY" if val['likely_energy'] else "💡 POSSIBLE"
            if 'scale' in val:
                print(f"   • {likelihood}: {val['value']:.3f} kWh (raw: {val['raw_value']}, scale: 1/{val['scale']}) at pos {val['position']} - {val['encoding']}")
            else:
                print(f"   • {likelihood}: {val['value']} at pos {val['position']} - {val['encoding']}")
                
    if cosem_analysis['errors']:
        print(f"\n⚠️  Parsing Errors:")
        for error in cosem_analysis['errors']:
            print(f"   • {error}")

def main():
    encryption_key = "5913F89BDEDBF557D3A2C85442856C98"
    
    print("🔬 DETAILED COSEM/OBIS ANALYSIS")
    print("=" * 80)
    
    # Analyze first few frames that contain interesting data
    with open('optimized_frames.log', 'r') as f:
        frames_to_analyze = [1, 3, 5, 8, 10]  # Analyze these frame numbers
        
        for line_num, line in enumerate(f, 1):
            if line_num in frames_to_analyze and line.strip():
                analyze_decrypted_frame(line.strip(), encryption_key, line_num)

if __name__ == "__main__":
    main()