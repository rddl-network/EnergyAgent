#!/usr/bin/env python3
"""
Detailed frame parser showing byte-by-byte interpretation of HDLC and DLMS structures
"""

import binascii
from Crypto.Cipher import AES
from Crypto.Util import Counter
import struct
from datetime import datetime

def parse_hdlc_header(frame_bytes):
    """Parse and explain HDLC header byte by byte"""
    if len(frame_bytes) < 22:
        return None
    
    hdlc_info = {
        'raw_bytes': frame_bytes[:22].hex(),
        'structure': {}
    }
    
    # HDLC Frame structure based on our analysis
    hdlc_info['structure'] = {
        'byte_0': {
            'value': f"0x{frame_bytes[0]:02x}",
            'meaning': 'HDLC Flag - Frame start delimiter',
            'interpretation': 'Always 0x7E for HDLC frames'
        },
        'bytes_1_2': {
            'value': f"0x{frame_bytes[1]:02x}{frame_bytes[2]:02x}",
            'meaning': 'Frame Format + Length',
            'interpretation': f'Format type and frame length indicator'
        },
        'bytes_3_6': {
            'value': f"{frame_bytes[3:7].hex()}",
            'meaning': 'Destination Address',
            'interpretation': 'HDLC destination address (4 bytes)'
        },
        'bytes_7_14': {
            'value': f"{frame_bytes[7:15].hex()}",
            'meaning': 'Source Address / System Title',
            'interpretation': 'HDLC source address - likely system identifier'
        },
        'bytes_15_18': {
            'value': f"{frame_bytes[15:19].hex()}",
            'meaning': 'HDLC Control Fields',
            'interpretation': 'Control information, sequence numbers, frame type'
        },
        'byte_19': {
            'value': f"0x{frame_bytes[19]:02x}",
            'meaning': 'HDLC Control/MSB Flag',
            'interpretation': f'MSB flag - we found this is 0x{frame_bytes[19]:02x} (not 0x95 as expected)'
        },
        'bytes_20_21': {
            'value': f"{frame_bytes[20:22].hex()}",
            'meaning': 'Frame Counter (DLMS)',
            'interpretation': f'2-byte frame counter = {struct.unpack(">H", frame_bytes[20:22])[0]} (big-endian)'
        }
    }
    
    return hdlc_info

def parse_dlms_structure(decrypted_data, frame_counter):
    """Parse and explain DLMS structure after decryption"""
    if not decrypted_data:
        return None
    
    dlms_info = {
        'raw_bytes': decrypted_data[:min(50, len(decrypted_data))].hex(),  # First 50 bytes
        'total_length': len(decrypted_data),
        'structure_analysis': {},
        'data_elements': {
            'obis_codes': [],
            'energy_values': [],
            'timestamps': [],
            'other_data': []
        }
    }
    
    # Look for DLMS/COSEM structure patterns
    dlms_info['structure_analysis'] = analyze_dlms_patterns(decrypted_data)
    
    # Extract specific data elements
    dlms_info['data_elements']['obis_codes'] = find_obis_codes(decrypted_data)
    dlms_info['data_elements']['energy_values'] = find_energy_values_detailed(decrypted_data)
    dlms_info['data_elements']['timestamps'] = find_timestamps_detailed(decrypted_data)
    dlms_info['data_elements']['other_data'] = analyze_other_patterns(decrypted_data)
    
    return dlms_info

def analyze_dlms_patterns(data):
    """Analyze DLMS/COSEM patterns in decrypted data"""
    patterns = {}
    
    # Check for common DLMS patterns
    if len(data) >= 4:
        patterns['possible_pdu_start'] = {
            'bytes_0_3': data[0:4].hex(),
            'interpretation': 'Possible DLMS PDU header or data start'
        }
    
    # Look for data type indicators (DLMS data types)
    dlms_data_types = {
        0x01: 'Array',
        0x02: 'Structure', 
        0x09: 'Octet string',
        0x0A: 'Visible string',
        0x0F: 'Integer (signed 8-bit)',
        0x10: 'Integer (signed 16-bit)',
        0x11: 'Integer (unsigned 32-bit)',
        0x12: 'Integer (signed 32-bit)',
        0x15: 'Integer (signed 64-bit)',
        0x16: 'Integer (unsigned 64-bit)',
        0x19: 'Date-time',
    }
    
    type_occurrences = []
    for i, byte in enumerate(data[:30]):  # Check first 30 bytes
        if byte in dlms_data_types:
            type_occurrences.append({
                'position': i,
                'byte': f'0x{byte:02x}',
                'type': dlms_data_types[byte]
            })
    
    patterns['data_type_indicators'] = type_occurrences
    
    return patterns

def find_obis_codes(data):
    """Find and explain OBIS codes in the data"""
    obis_codes = []
    
    # Look for standard OBIS patterns
    obis_patterns = {
        b'\x01\x08\x00': '1.8.0 - Total Active Energy Import',
        b'\x01\x08\x01': '1.8.1 - Active Energy Import (Tariff 1)',
        b'\x01\x08\x02': '1.8.2 - Active Energy Import (Tariff 2)',
        b'\x02\x08\x00': '2.8.0 - Total Active Energy Export',
        b'\x01\x07\x00': '1.7.0 - Instantaneous Active Power',
        b'\x00\x00\x60': '0.0.96 - General Purpose Object',
    }
    
    for pattern, meaning in obis_patterns.items():
        pos = 0
        while pos < len(data) - 2:
            pos = data.find(pattern, pos)
            if pos == -1:
                break
            
            obis_codes.append({
                'position': pos,
                'bytes': pattern.hex(),
                'pattern': '.'.join([str(b) for b in pattern]),
                'meaning': meaning,
                'surrounding_context': data[max(0, pos-5):pos+8].hex()
            })
            pos += 1
    
    return obis_codes

def find_energy_values_detailed(data):
    """Find energy values with detailed analysis"""
    energy_values = []
    
    for i in range(len(data) - 7):
        try:
            # Try 16-bit big-endian
            val16 = struct.unpack('>H', data[i:i+2])[0]
            if 15000 <= val16 <= 18000:  # Reasonable kWh range
                energy_values.append({
                    'position': i,
                    'value': val16,
                    'type': '16-bit big-endian',
                    'bytes': data[i:i+2].hex(),
                    'interpretation': f'{val16} kWh (likely energy reading)',
                    'context_before': data[max(0, i-3):i].hex(),
                    'context_after': data[i+2:i+5].hex()
                })
            
            # Try 32-bit big-endian
            if i <= len(data) - 4:
                val32 = struct.unpack('>I', data[i:i+4])[0]
                if 15000 <= val32 <= 18000:  # Reasonable kWh range
                    energy_values.append({
                        'position': i,
                        'value': val32,
                        'type': '32-bit big-endian',
                        'bytes': data[i:i+4].hex(),
                        'interpretation': f'{val32} kWh (likely energy reading)',
                        'context_before': data[max(0, i-3):i].hex(),
                        'context_after': data[i+4:i+7].hex()
                    })
                    
        except:
            continue
    
    return energy_values

def find_timestamps_detailed(data):
    """Find timestamps with detailed analysis"""
    timestamps = []
    
    for i in range(len(data) - 3):
        try:
            # Try 32-bit big-endian timestamp
            timestamp = struct.unpack('>I', data[i:i+4])[0]
            # Check if it's a reasonable timestamp (2020-2030)
            if 1577836800 < timestamp < 1893456000:  # Jan 1 2020 to Jan 1 2030
                dt = datetime.fromtimestamp(timestamp)
                timestamps.append({
                    'position': i,
                    'timestamp': timestamp,
                    'bytes': data[i:i+4].hex(),
                    'datetime': dt.strftime('%Y-%m-%d %H:%M:%S'),
                    'interpretation': f'Unix timestamp -> {dt.strftime("%Y-%m-%d %H:%M:%S")}',
                    'context_before': data[max(0, i-3):i].hex(),
                    'context_after': data[i+4:i+7].hex()
                })
        except:
            continue
    
    # Remove duplicates
    seen_timestamps = set()
    unique_timestamps = []
    for ts in timestamps:
        if ts['timestamp'] not in seen_timestamps:
            seen_timestamps.add(ts['timestamp'])
            unique_timestamps.append(ts)
    
    return sorted(unique_timestamps, key=lambda x: x['timestamp'])

def analyze_other_patterns(data):
    """Analyze other interesting patterns in the data"""
    patterns = []
    
    # Look for repeating byte patterns
    for pattern_len in [2, 3, 4]:
        for i in range(len(data) - pattern_len * 2):
            pattern = data[i:i+pattern_len]
            # Look for the same pattern later in the data
            next_occurrence = data.find(pattern, i + pattern_len)
            if next_occurrence != -1:
                patterns.append({
                    'type': f'Repeating {pattern_len}-byte pattern',
                    'pattern': pattern.hex(),
                    'first_position': i,
                    'second_position': next_occurrence,
                    'interpretation': 'Possible structured data or checksum'
                })
                break  # Only report first occurrence of each pattern
    
    return patterns[:5]  # Limit to first 5 patterns

def decrypt_frame_detailed(frame_hex, encryption_key):
    """Decrypt frame with detailed logging"""
    try:
        frame_bytes = bytes.fromhex(frame_hex.replace(' ', ''))
        if len(frame_bytes) < 23:
            return None
            
        key = bytes.fromhex(encryption_key)
        frame_counter = frame_bytes[20:22]  # 2-byte frame counter
        ciphertext = frame_bytes[22:]  # Encrypted data
        
        # Construct nonce (working method)
        system_title = b"ISKRAAM5"
        nonce = system_title + frame_counter + b'\x00\x00' + bytes([0x30]) + b'\x00\x00\x02'
        
        # Decrypt
        ctr = Counter.new(128, initial_value=1)
        cipher = AES.new(key, AES.MODE_CTR, counter=ctr)
        decrypted = cipher.decrypt(ciphertext)
        
        return {
            'frame_counter': struct.unpack('>H', frame_counter)[0],
            'decrypted': decrypted,
            'success': True,
            'encryption_details': {
                'system_title': system_title.hex(),
                'frame_counter_bytes': frame_counter.hex(),
                'nonce': nonce.hex(),
                'ciphertext_length': len(ciphertext)
            }
        }
        
    except Exception as e:
        return {'success': False, 'error': str(e)}

def analyze_single_frame(frame_hex, encryption_key, frame_number):
    """Complete analysis of a single frame"""
    print(f"🔍 DETAILED FRAME ANALYSIS - Frame {frame_number}")
    print("=" * 70)
    
    # Convert to bytes
    frame_bytes = bytes.fromhex(frame_hex.replace(' ', ''))
    
    print(f"📏 Frame Length: {len(frame_bytes)} bytes")
    print(f"📋 Raw Frame: {frame_hex[:100]}{'...' if len(frame_hex) > 100 else ''}")
    print()
    
    # Parse HDLC Header
    print("🔗 HDLC HEADER ANALYSIS:")
    print("-" * 30)
    hdlc_info = parse_hdlc_header(frame_bytes)
    
    if hdlc_info:
        for field_name, field_info in hdlc_info['structure'].items():
            print(f"{field_name:12}: {field_info['value']:20} | {field_info['meaning']}")
            print(f"{'':12}  {field_info['interpretation']}")
            print()
    
    # Decrypt and analyze DLMS
    print("🔐 DLMS DECRYPTION & ANALYSIS:")
    print("-" * 35)
    
    result = decrypt_frame_detailed(frame_hex, encryption_key)
    
    if result and result['success']:
        print(f"✅ Decryption successful!")
        print(f"🔑 System Title: {result['encryption_details']['system_title']}")
        print(f"🔢 Frame Counter: {result['encryption_details']['frame_counter_bytes']} = {result['frame_counter']}")
        print(f"🎯 Nonce: {result['encryption_details']['nonce']}")
        print(f"📦 Ciphertext Length: {result['encryption_details']['ciphertext_length']} bytes")
        print()
        
        # Analyze DLMS structure  
        dlms_info = parse_dlms_structure(result['decrypted'], result['frame_counter'])
        
        if dlms_info:
            print("📊 DLMS STRUCTURE ANALYSIS:")
            print("-" * 28)
            print(f"Decrypted Length: {dlms_info['total_length']} bytes")
            print(f"First 50 bytes: {dlms_info['raw_bytes']}")
            print()
            
            # Show DLMS patterns
            if dlms_info['structure_analysis']['data_type_indicators']:
                print("🏷️  DLMS Data Type Indicators:")
                for indicator in dlms_info['structure_analysis']['data_type_indicators']:
                    print(f"   Pos {indicator['position']:2d}: {indicator['byte']} = {indicator['type']}")
                print()
            
            # Show OBIS codes
            if dlms_info['data_elements']['obis_codes']:
                print("🎯 OBIS CODES FOUND:")
                for obis in dlms_info['data_elements']['obis_codes']:
                    print(f"   Pos {obis['position']:2d}: {obis['pattern']} = {obis['meaning']}")
                    print(f"         Context: ...{obis['surrounding_context']}...")
                print()
            
            # Show energy values
            if dlms_info['data_elements']['energy_values']:
                print("⚡ ENERGY VALUES FOUND:")
                for energy in dlms_info['data_elements']['energy_values'][:5]:  # Show first 5
                    print(f"   Pos {energy['position']:2d}: {energy['bytes']} = {energy['interpretation']}")
                    print(f"         Context: {energy['context_before']}[{energy['bytes']}]{energy['context_after']}")
                print()
            
            # Show timestamps
            if dlms_info['data_elements']['timestamps']:
                print("⏰ TIMESTAMPS FOUND:")
                for ts in dlms_info['data_elements']['timestamps'][:5]:  # Show first 5
                    print(f"   Pos {ts['position']:2d}: {ts['bytes']} = {ts['interpretation']}")
                    print(f"         Context: {ts['context_before']}[{ts['bytes']}]{ts['context_after']}")
                print()
            
            # Show other patterns
            if dlms_info['data_elements']['other_data']:
                print("🔍 OTHER PATTERNS:")
                for pattern in dlms_info['data_elements']['other_data']:
                    print(f"   {pattern['type']}: {pattern['pattern']} at positions {pattern['first_position']}, {pattern['second_position']}")
                print()
    
    else:
        print(f"❌ Decryption failed: {result.get('error', 'Unknown error')}")
    
    print("=" * 70)

def main():
    """Demonstrate detailed frame parsing"""
    encryption_key = '5913F89BDEDBF557D3A2C85442856C98'
    
    # Read first few frames for detailed analysis
    with open('../optimized_frames.log', 'r') as f:
        frames = [line.strip() for line in f if line.strip()][:3]  # First 3 frames
    
    for i, frame_hex in enumerate(frames, 1):
        analyze_single_frame(frame_hex, encryption_key, i)
        if i < len(frames):
            print("\n" + "🔄 NEXT FRAME" + "\n")

if __name__ == "__main__":
    main()