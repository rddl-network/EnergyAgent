#!/usr/bin/env python3

"""
Corrected frame analysis using AES-GCM-128 encryption as specified in the documentation
Following IEC 62056-5-3 Ed.3 - DLMS/COSEM and NIST SP 800-38D 8.2.1
"""

import binascii
from typing import Dict, List, Tuple, Any, Optional
from Crypto.Cipher import AES
import struct
from datetime import datetime

def parse_frame_with_gcm(frame_hex: str, encryption_key: str) -> Optional[Dict]:
    """Parse frame using correct AES-GCM-128 decryption"""
    
    try:
        frame_hex_clean = frame_hex.replace(' ', '')
        frame_bytes = bytes.fromhex(frame_hex_clean)
        
        if len(frame_bytes) < 35:  # Need header + counter + data + GCM tag (16 bytes)
            return None
            
        key = bytes.fromhex(encryption_key)
        
        # HDLC structure based on our analysis:
        # Bytes 0-19: HDLC header (constant)
        # Bytes 20-21: Frame counter (2 bytes, varies)
        # Bytes 22 to -16: Encrypted data
        # Last 16 bytes: GCM authentication tag
        
        frame_counter = frame_bytes[20:22]  # 2-byte frame counter
        
        # For GCM, we need to separate the ciphertext and the authentication tag
        if len(frame_bytes) < 38:  # At minimum need some encrypted data + 16-byte tag
            return None
            
        # Last 16 bytes are the GCM authentication tag
        ciphertext = frame_bytes[22:-16]
        auth_tag = frame_bytes[-16:]
        
        # Construct IV (Initialization Vector) according to NIST SP 800-38D 8.2.1
        # and IEC 62056-5-3 Ed.3 - 5.3.3.7.3
        system_title = b"ISKRAAM5"  # 8 bytes
        
        # Try different IV constructions
        iv_variants = [
            # Standard DLMS IV construction
            system_title + frame_counter + b'\x00\x00\x30\x00',  # 12 bytes total
            system_title + frame_counter + b'\x30\x00',          # 10 bytes, then pad to 12
            system_title + frame_counter + b'\x00\x30',          # Alternative
            system_title + b'\x00\x00' + frame_counter + b'\x30\x00',  # With padding
        ]
        
        frame_counter_int = struct.unpack('>H', frame_counter)[0]  # Big-endian 16-bit
        
        for i, iv in enumerate(iv_variants):
            try:
                # Ensure IV is exactly 12 bytes for GCM
                if len(iv) < 12:
                    iv = iv + b'\x00' * (12 - len(iv))
                elif len(iv) > 12:
                    iv = iv[:12]
                
                # AES-GCM decryption
                cipher = AES.new(key, AES.MODE_GCM, nonce=iv)
                
                # For DLMS, we might have additional authenticated data (AAD)
                # Try with and without AAD
                for aad in [None, b'', frame_bytes[:22]]:  # No AAD, empty AAD, or header as AAD
                    try:
                        cipher_copy = AES.new(key, AES.MODE_GCM, nonce=iv)
                        if aad is not None:
                            cipher_copy.update(aad)
                        
                        decrypted = cipher_copy.decrypt_and_verify(ciphertext, auth_tag)
                        
                        return {
                            'frame_counter': frame_counter.hex(),
                            'frame_counter_int': frame_counter_int,
                            'decrypted': decrypted,
                            'decrypted_hex': decrypted.hex(),
                            'ciphertext_length': len(ciphertext),
                            'auth_tag': auth_tag.hex(),
                            'iv': iv.hex(),
                            'iv_variant': i,
                            'aad_used': aad.hex() if aad else 'None',
                            'success': True
                        }
                    except Exception:
                        continue
                        
            except Exception:
                continue
                
        return None
        
    except Exception as e:
        return None

def analyze_dlms_data_types(decrypted_data: bytes) -> Dict:
    """Analyze DLMS/COSEM data types according to the specification"""
    
    results = {
        'octet_string_12_datetime': [],  # Date/Time format
        'unsigned32_values': [],         # Energy values (1.7.0, 2.7.0, etc.)
        'obis_codes': [],
        'data_structures': []
    }
    
    hex_data = decrypted_data.hex()
    
    # Look for OBIS codes mentioned in spec
    obis_patterns = {
        '1.7.0': '01070000ff',  # Current power
        '2.7.0': '02070000ff',  # Current power (reverse)
        '1.8.0': '01080000ff',  # Total energy consumed
        '1.8.1': '01080100ff',  # Energy tariff 1
        '1.8.2': '01080200ff',  # Energy tariff 2
    }
    
    for obis_name, pattern in obis_patterns.items():
        pos = hex_data.find(pattern)
        if pos >= 0:
            byte_pos = pos // 2
            results['obis_codes'].append({
                'obis': obis_name,
                'pattern': pattern,
                'position': byte_pos,
                'hex_pos': pos
            })
    
    # Look for Octet-String 12 (Date/Time) - Type code 09 followed by 0C (12 bytes)
    for pos in range(len(decrypted_data) - 13):
        if decrypted_data[pos] == 0x09 and decrypted_data[pos + 1] == 0x0C:
            # This is an Octet-String with 12 bytes - likely datetime
            datetime_data = decrypted_data[pos + 2:pos + 14]
            
            # Try to parse as DLMS datetime format
            try:
                # DLMS datetime: year(2), month(1), day(1), dow(1), hour(1), minute(1), second(1), hundredths(1), deviation(2), status(1)
                if len(datetime_data) >= 12:
                    year = struct.unpack('>H', datetime_data[0:2])[0]
                    month = datetime_data[2]
                    day = datetime_data[3]
                    hour = datetime_data[5]
                    minute = datetime_data[6]
                    second = datetime_data[7]
                    
                    if 2020 <= year <= 2030 and 1 <= month <= 12 and 1 <= day <= 31:
                        dt = datetime(year, month, day, hour, minute, second)
                        results['octet_string_12_datetime'].append({
                            'position': pos,
                            'datetime': dt.strftime('%Y-%m-%d %H:%M:%S'),
                            'raw_bytes': datetime_data.hex(),
                            'year': year,
                            'month': month,
                            'day': day,
                            'hour': hour,
                            'minute': minute,
                            'second': second
                        })
            except:
                pass
    
    # Look for Unsigned32 values (Type code 06)
    for pos in range(len(decrypted_data) - 4):
        if decrypted_data[pos] == 0x06:  # Unsigned32 type
            try:
                value = struct.unpack('>I', decrypted_data[pos + 1:pos + 5])[0]
                # Check if it's in reasonable range for energy values
                if 15000 <= value <= 20000:  # kWh range
                    results['unsigned32_values'].append({
                        'position': pos,
                        'value': value,
                        'raw_bytes': decrypted_data[pos + 1:pos + 5].hex(),
                        'type': 'Unsigned32'
                    })
            except:
                pass
    
    # Also check for scaled values or different encodings
    for pos in range(len(decrypted_data) - 1):
        try:
            # 16-bit values
            val16 = struct.unpack('>H', decrypted_data[pos:pos+2])[0]
            if 16000 <= val16 <= 17000:
                results['unsigned32_values'].append({
                    'position': pos,
                    'value': val16,
                    'raw_bytes': decrypted_data[pos:pos+2].hex(),
                    'type': 'Unsigned16'
                })
        except:
            pass
    
    return results

def analyze_all_frames_with_gcm(filename: str, encryption_key: str):
    """Analyze all frames using AES-GCM-128 decryption"""
    
    print("🔐 AES-GCM-128 FRAME ANALYSIS (Correct Encryption Mode)")
    print("Following IEC 62056-5-3 Ed.3 - DLMS/COSEM specification")
    print("=" * 80)
    
    successful_frames = []
    failed_frames = []
    
    with open(filename, 'r') as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
                
            result = parse_frame_with_gcm(line, encryption_key)
            if result:
                result['line_number'] = line_num
                result['raw_frame'] = line
                
                # Analyze DLMS data types
                analysis = analyze_dlms_data_types(result['decrypted'])
                result.update(analysis)
                
                successful_frames.append(result)
            else:
                failed_frames.append(line_num)
    
    print(f"✅ Successfully decrypted: {len(successful_frames)}/{len(successful_frames) + len(failed_frames)} frames")
    
    if failed_frames:
        print(f"❌ Failed frames (first 10): {failed_frames[:10]}")
    
    if not successful_frames:
        print("❌ No frames could be decrypted with AES-GCM. This might indicate:")
        print("   - Different key derivation method")
        print("   - Different IV construction")
        print("   - Additional authentication data required")
        return []
    
    # Sort frames by frame counter
    successful_frames.sort(key=lambda x: x['frame_counter_int'])
    
    print(f"\n🔢 FRAME PROGRESSION WITH CORRECT ENCRYPTION:")
    print("Line | Counter | DateTime (Octet-String 12) | Unsigned32 Values | IV Variant")
    print("-" * 90)
    
    for frame in successful_frames[:20]:
        # Format datetime info
        datetime_str = "No datetime"
        if frame['octet_string_12_datetime']:
            datetime_str = frame['octet_string_12_datetime'][0]['datetime']
        
        # Format energy values
        energy_str = f"{len(frame['unsigned32_values'])} values"
        if frame['unsigned32_values']:
            sample_value = frame['unsigned32_values'][0]['value']
            energy_str = f"{len(frame['unsigned32_values'])} values (e.g., {sample_value})"
        
        print(f"{frame['line_number']:4d} | {frame['frame_counter_int']:7d} | {datetime_str:23s} | {energy_str:17s} | IV-{frame['iv_variant']}")
    
    if len(successful_frames) > 20:
        print(f"... ({len(successful_frames) - 20} more frames)")
    
    # Analyze progression
    if len(successful_frames) > 1:
        print(f"\n📈 DATA PROGRESSION ANALYSIS:")
        
        # DateTime progression
        frames_with_datetime = [f for f in successful_frames if f['octet_string_12_datetime']]
        if len(frames_with_datetime) > 1:
            print(f"   📅 DateTime progression ({len(frames_with_datetime)} frames with datetime):")
            for i, frame in enumerate(frames_with_datetime[:5]):
                dt_info = frame['octet_string_12_datetime'][0]
                print(f"      Counter {frame['frame_counter_int']:5d}: {dt_info['datetime']}")
        
        # Energy value progression
        frames_with_energy = [f for f in successful_frames if f['unsigned32_values']]
        if len(frames_with_energy) > 1:
            print(f"   ⚡ Energy progression ({len(frames_with_energy)} frames with energy):")
            prev_energy = None
            for frame in frames_with_energy[:10]:
                energy_val = frame['unsigned32_values'][0]['value']
                change_str = ""
                if prev_energy is not None:
                    change = energy_val - prev_energy
                    change_str = f"({change:+d})"
                
                print(f"      Counter {frame['frame_counter_int']:5d}: {energy_val:5d} kWh {change_str}")
                prev_energy = energy_val
    
    # Summary
    total_datetimes = sum(len(f['octet_string_12_datetime']) for f in successful_frames)
    total_energy_values = sum(len(f['unsigned32_values']) for f in successful_frames)
    total_obis_codes = sum(len(f['obis_codes']) for f in successful_frames)
    
    print(f"\n📊 SUMMARY:")
    print(f"   Frames successfully decrypted: {len(successful_frames)}")
    print(f"   Octet-String 12 (DateTime) found: {total_datetimes}")
    print(f"   Unsigned32 values found: {total_energy_values}")
    print(f"   OBIS codes identified: {total_obis_codes}")
    
    return successful_frames

def main():
    encryption_key = "5913F89BDEDBF557D3A2C85442856C98"
    filename = "optimized_frames.log"
    
    successful_frames = analyze_all_frames_with_gcm(filename, encryption_key)
    
    if successful_frames:
        print(f"\n🎯 ENCRYPTION MODE: AES-GCM-128 successful!")
        print(f"   Frame counter range: {successful_frames[0]['frame_counter_int']} - {successful_frames[-1]['frame_counter_int']}")
    else:
        print(f"\n⚠️  AES-GCM-128 decryption failed. Possible reasons:")
        print(f"   - Key derivation differs from expected")
        print(f"   - IV construction needs adjustment")
        print(f"   - Additional authenticated data required")
        print(f"   - Frame structure interpretation incorrect")

if __name__ == "__main__":
    main()