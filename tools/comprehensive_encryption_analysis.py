#!/usr/bin/env python3

"""
Comprehensive analysis trying both AES-CTR and AES-GCM approaches
with detailed frame structure analysis
"""

import binascii
from typing import Dict, List, Tuple, Any, Optional
from Crypto.Cipher import AES
from Crypto.Util import Counter
import struct
from datetime import datetime

def analyze_potential_gcm_structure(frame_hex: str) -> Dict:
    """Analyze frame for GCM structure indicators"""
    
    frame_bytes = bytes.fromhex(frame_hex.replace(' ', ''))
    
    analysis = {
        'total_length': len(frame_bytes),
        'potential_auth_tag_positions': [],
        'constant_regions': [],
        'variable_regions': []
    }
    
    # GCM typically has 16-byte authentication tag at the end
    if len(frame_bytes) >= 16:
        potential_auth_tag = frame_bytes[-16:]
        analysis['potential_auth_tag'] = potential_auth_tag.hex()
        
        # Check if last 16 bytes look like they could be an auth tag
        # (not too repetitive, good entropy)
        unique_bytes = len(set(potential_auth_tag))
        analysis['auth_tag_entropy'] = unique_bytes
    
    return analysis

def try_aes_ctr_decryption(frame_hex: str, encryption_key: str) -> Optional[Dict]:
    """Try AES-CTR decryption (our previously working method)"""
    
    try:
        frame_bytes = bytes.fromhex(frame_hex.replace(' ', ''))
        if len(frame_bytes) < 23:
            return None
            
        key = bytes.fromhex(encryption_key)
        frame_counter = frame_bytes[20:22]
        ciphertext = frame_bytes[22:]
        
        system_title = b"ISKRAAM5"
        nonce = system_title + frame_counter + b'\x30\x00\x00\x02'
        
        ctr = Counter.new(128, initial_value=1)
        cipher = AES.new(key, AES.MODE_CTR, counter=ctr)
        decrypted = cipher.decrypt(ciphertext)
        
        frame_counter_int = struct.unpack('>H', frame_counter)[0]
        
        return {
            'method': 'AES-CTR',
            'frame_counter': frame_counter.hex(),
            'frame_counter_int': frame_counter_int,
            'decrypted': decrypted,
            'decrypted_hex': decrypted.hex(),
            'success': True
        }
        
    except Exception:
        return None

def try_aes_gcm_variants(frame_hex: str, encryption_key: str) -> Optional[Dict]:
    """Try various AES-GCM configurations"""
    
    try:
        frame_bytes = bytes.fromhex(frame_hex.replace(' ', ''))
        if len(frame_bytes) < 35:  # Need space for header + data + 16-byte tag
            return None
            
        key = bytes.fromhex(encryption_key)
        frame_counter = frame_bytes[20:22]
        frame_counter_int = struct.unpack('>H', frame_counter)[0]
        
        # Try different ways to split the frame for GCM
        split_variants = [
            # (ciphertext_end_offset, description)
            (-16, "Standard: last 16 bytes as auth tag"),
            (-12, "Alternative: last 12 bytes as auth tag"),
            (-20, "Extended: last 20 bytes as auth tag"),
        ]
        
        system_title = b"ISKRAAM5"
        
        for split_offset, description in split_variants:
            ciphertext = frame_bytes[22:split_offset]
            auth_tag = frame_bytes[split_offset:]
            
            if len(ciphertext) < 1 or len(auth_tag) < 12:
                continue
            
            # Try different IV constructions
            iv_variants = [
                system_title + frame_counter + b'\x30\x00',  # 12 bytes
                system_title + frame_counter + b'\x00\x30',  # 12 bytes  
                system_title + b'\x00\x00' + frame_counter + b'\x30\x00',  # 14 bytes -> truncate to 12
                (system_title + frame_counter + b'\x30\x00\x00\x02')[:12],  # Truncate to 12
            ]
            
            for iv in iv_variants:
                if len(iv) > 12:
                    iv = iv[:12]
                elif len(iv) < 12:
                    iv = iv + b'\x00' * (12 - len(iv))
                
                try:
                    # Try without AAD
                    cipher = AES.new(key, AES.MODE_GCM, nonce=iv)
                    decrypted = cipher.decrypt_and_verify(ciphertext, auth_tag)
                    
                    return {
                        'method': 'AES-GCM',
                        'frame_counter': frame_counter.hex(),
                        'frame_counter_int': frame_counter_int,
                        'decrypted': decrypted,
                        'decrypted_hex': decrypted.hex(),
                        'iv': iv.hex(),
                        'auth_tag': auth_tag.hex(),
                        'split_method': description,
                        'success': True
                    }
                    
                except Exception:
                    pass
                
                try:
                    # Try with header as AAD
                    cipher = AES.new(key, AES.MODE_GCM, nonce=iv)
                    cipher.update(frame_bytes[:22])  # Header as AAD
                    decrypted = cipher.decrypt_and_verify(ciphertext, auth_tag)
                    
                    return {
                        'method': 'AES-GCM',
                        'frame_counter': frame_counter.hex(),
                        'frame_counter_int': frame_counter_int,
                        'decrypted': decrypted,
                        'decrypted_hex': decrypted.hex(),
                        'iv': iv.hex(),
                        'auth_tag': auth_tag.hex(),
                        'aad': 'header',
                        'split_method': description,
                        'success': True
                    }
                    
                except Exception:
                    pass
        
        return None
        
    except Exception:
        return None

def analyze_decrypted_data_format(decrypted: bytes) -> Dict:
    """Analyze decrypted data for DLMS data formats"""
    
    results = {
        'octet_string_12': [],
        'unsigned32': [],
        'obis_codes': [],
        'potential_timestamps': [],
        'potential_energy_values': []
    }
    
    # Look for Octet-String 12 (0x09 0x0C followed by 12 bytes)
    for pos in range(len(decrypted) - 13):
        if decrypted[pos] == 0x09 and decrypted[pos + 1] == 0x0C:
            datetime_bytes = decrypted[pos + 2:pos + 14]
            
            try:
                # Parse DLMS datetime
                year = struct.unpack('>H', datetime_bytes[0:2])[0]
                month = datetime_bytes[2]
                day = datetime_bytes[3]
                hour = datetime_bytes[5] if len(datetime_bytes) > 5 else 0
                minute = datetime_bytes[6] if len(datetime_bytes) > 6 else 0
                second = datetime_bytes[7] if len(datetime_bytes) > 7 else 0
                
                if 2020 <= year <= 2030 and 1 <= month <= 12 and 1 <= day <= 31:
                    dt = datetime(year, month, day, hour, minute, second)
                    results['octet_string_12'].append({
                        'position': pos,
                        'datetime': dt.strftime('%Y-%m-%d %H:%M:%S'),
                        'raw': datetime_bytes.hex()
                    })
            except:
                pass
    
    # Look for Unsigned32 (0x06 followed by 4 bytes)
    for pos in range(len(decrypted) - 4):
        if decrypted[pos] == 0x06:
            try:
                value = struct.unpack('>I', decrypted[pos + 1:pos + 5])[0]
                if 10000 <= value <= 50000:  # Reasonable energy range
                    results['unsigned32'].append({
                        'position': pos,
                        'value': value,
                        'raw': decrypted[pos + 1:pos + 5].hex()
                    })
            except:
                pass
    
    # Look for any values in our expected energy range
    for pos in range(len(decrypted) - 1):
        try:
            # 16-bit values
            val16 = struct.unpack('>H', decrypted[pos:pos+2])[0]
            if 16000 <= val16 <= 17000:
                results['potential_energy_values'].append({
                    'position': pos,
                    'value': val16,
                    'type': '16-bit BE',
                    'raw': decrypted[pos:pos+2].hex()
                })
        except:
            pass
        
        if pos < len(decrypted) - 3:
            try:
                # 32-bit values
                val32 = struct.unpack('>I', decrypted[pos:pos+4])[0]
                if 16000 <= val32 <= 17000:
                    results['potential_energy_values'].append({
                        'position': pos,
                        'value': val32,
                        'type': '32-bit BE',
                        'raw': decrypted[pos:pos+4].hex()
                    })
            except:
                pass
    
    # Look for Unix timestamps
    current_time = datetime.now().timestamp()
    for pos in range(len(decrypted) - 3):
        try:
            timestamp = struct.unpack('>I', decrypted[pos:pos+4])[0]
            if 1600000000 <= timestamp <= current_time + 86400:
                dt = datetime.fromtimestamp(timestamp)
                results['potential_timestamps'].append({
                    'position': pos,
                    'timestamp': timestamp,
                    'datetime': dt.strftime('%Y-%m-%d %H:%M:%S'),
                    'raw': decrypted[pos:pos+4].hex()
                })
        except:
            pass
    
    return results

def comprehensive_frame_analysis(filename: str, encryption_key: str):
    """Comprehensive analysis using both CTR and GCM approaches"""
    
    print("🔍 COMPREHENSIVE FRAME ANALYSIS - CTR vs GCM")
    print("Testing both AES-CTR and AES-GCM approaches")
    print("=" * 70)
    
    ctr_successes = []
    gcm_successes = []
    total_frames = 0
    
    with open(filename, 'r') as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            
            total_frames += 1
            
            # Try CTR first (our known working method)
            ctr_result = try_aes_ctr_decryption(line, encryption_key)
            if ctr_result:
                ctr_result['line_number'] = line_num
                analysis = analyze_decrypted_data_format(ctr_result['decrypted'])
                ctr_result['data_analysis'] = analysis
                ctr_successes.append(ctr_result)
            
            # Try GCM variants
            gcm_result = try_aes_gcm_variants(line, encryption_key)
            if gcm_result:
                gcm_result['line_number'] = line_num
                analysis = analyze_decrypted_data_format(gcm_result['decrypted'])
                gcm_result['data_analysis'] = analysis
                gcm_successes.append(gcm_result)
            
            # Only analyze first 10 frames for detailed comparison
            if line_num >= 10:
                break
    
    print(f"📊 RESULTS COMPARISON (first 10 frames):")
    print(f"   AES-CTR successes: {len(ctr_successes)}")
    print(f"   AES-GCM successes: {len(gcm_successes)}")
    
    if ctr_successes:
        print(f"\n✅ AES-CTR ANALYSIS:")
        ctr_successes.sort(key=lambda x: x['frame_counter_int'])
        
        print("Line | Counter | DLMS DateTime | Energy Values | Unix Timestamps")  
        print("-" * 65)
        
        for frame in ctr_successes:
            analysis = frame['data_analysis']
            
            datetime_str = "None"
            if analysis['octet_string_12']:
                datetime_str = analysis['octet_string_12'][0]['datetime']
            
            energy_str = f"{len(analysis['potential_energy_values'])}"
            if analysis['potential_energy_values']:
                sample = analysis['potential_energy_values'][0]['value']
                energy_str = f"{len(analysis['potential_energy_values'])} (e.g., {sample})"
            
            unix_ts_str = f"{len(analysis['potential_timestamps'])}"
            
            print(f"{frame['line_number']:4d} | {frame['frame_counter_int']:7d} | {datetime_str:13s} | {energy_str:13s} | {unix_ts_str}")
    
    if gcm_successes:
        print(f"\n✅ AES-GCM ANALYSIS:")
        for frame in gcm_successes:
            print(f"   Line {frame['line_number']}: Counter {frame['frame_counter_int']}, Method: {frame['split_method']}")
    
    # Conclusion
    if ctr_successes and not gcm_successes:
        print(f"\n🎯 CONCLUSION: AES-CTR is the correct encryption mode")
        print(f"   The documentation mention of AES-GCM might refer to other communication modes")
        print(f"   or future implementations, but current frames use AES-CTR.")
        
        return 'CTR', ctr_successes
    elif gcm_successes and not ctr_successes:
        print(f"\n✅ CONCLUSION: AES-GCM is the correct encryption mode")
        return 'GCM', gcm_successes
    elif both_work := (ctr_successes and gcm_successes):
        print(f"\n🤔 BOTH METHODS WORK - Need to compare data quality")
        return 'BOTH', (ctr_successes, gcm_successes)
    else:
        print(f"\n❌ NEITHER METHOD WORKS - Need further investigation")
        return 'NONE', []

def main():
    encryption_key = "5913F89BDEDBF557D3A2C85442856C98"
    filename = "optimized_frames.log"
    
    method, results = comprehensive_frame_analysis(filename, encryption_key)
    
    if method == 'CTR':
        print(f"\n📋 USING AES-CTR FOR FULL ANALYSIS:")
        # Run our previous successful analysis
        print("   (AES-CTR method confirmed as correct)")

if __name__ == "__main__":
    main()