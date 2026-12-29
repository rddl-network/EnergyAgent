#!/usr/bin/env python3

"""
Comprehensive HDLC/DLMS/COSEM frame analyzer for Iskra AM550
Analyzes protocol structure and attempts decryption with customer key
"""

import binascii
from typing import Dict, List, Tuple, Any, Optional
from Crypto.Cipher import AES
from Crypto.Util import Counter
import struct

class FrameAnalyzer:
    def __init__(self, encryption_key: str):
        self.encryption_key = bytes.fromhex(encryption_key)
        self.frames = []
        
    def load_frames_from_file(self, filename: str) -> None:
        """Load frames from log file"""
        with open(filename, 'r') as f:
            for line_num, line in enumerate(f, 1):
                line = line.strip()
                if line:
                    # Remove spaces and convert to bytes
                    frame_hex = line.replace(' ', '')
                    try:
                        frame_bytes = bytes.fromhex(frame_hex)
                        self.frames.append({
                            'line': line_num,
                            'hex': frame_hex,
                            'bytes': frame_bytes,
                            'length': len(frame_bytes)
                        })
                    except ValueError:
                        print(f"⚠️  Invalid hex on line {line_num}: {line[:50]}...")
                        
        print(f"📁 Loaded {len(self.frames)} frames from {filename}")

    def analyze_hdlc_structure(self, frame: Dict) -> Dict:
        """Analyze HDLC frame structure for Iskra AM550"""
        bytes_data = frame['bytes']
        analysis = {
            'valid_hdlc': False,
            'flag': None,
            'frame_format': None,
            'length': None,
            'destination': None,
            'source': None,
            'control': None,
            'security_control': None,
            'frame_counter': None,
            'encrypted_data': None,
            'fcs': None,
            'errors': []
        }
        
        if len(bytes_data) < 20:
            analysis['errors'].append(f"Frame too short: {len(bytes_data)} bytes")
            return analysis
            
        # Check HDLC flag (should be 0x7E)
        if bytes_data[0] != 0x7E:
            analysis['errors'].append(f"Invalid HDLC flag: 0x{bytes_data[0]:02X} (expected 0x7E)")
        else:
            analysis['flag'] = bytes_data[0]
            
        # Frame format field - looking at pattern 7e 3b 3d 02
        analysis['frame_format'] = bytes_data[1:4].hex()
        
        # From the pattern, it looks like:
        # 7e = HDLC flag
        # 3b 3d = Frame format/addressing 
        # 02 = Control or part of addressing
        # a4 b4 f1 de 00 3b 28 4d = Destination address (8 bytes)
        # 4b 5a 57 75 = Frame counter (4 bytes) 
        # 03 = Security control
        # 4f = Source address
        # 02 = Control field
        # 96 = Security header or start of encrypted data
        
        # Try to parse based on observed pattern
        try:
            # Destination address appears to be at offset 4-11 (8 bytes)
            analysis['destination'] = bytes_data[4:12].hex()
            
            # Frame counter appears to be at offset 12-15 (4 bytes)
            analysis['frame_counter'] = bytes_data[12:16]
            
            # Security control at offset 16
            analysis['security_control'] = bytes_data[16]
            
            # Source address at offset 17
            analysis['source'] = bytes_data[17]
            
            # Control field at offset 18
            analysis['control'] = bytes_data[18]
            
            # Encrypted data starts at offset 19, ends 1 byte before end (FCS is last byte)
            analysis['encrypted_data'] = bytes_data[19:-1]
            
            # FCS is last byte
            analysis['fcs'] = bytes_data[-1:].hex()
            
            # Length is total frame length
            analysis['length'] = len(bytes_data)
            
            # Mark as valid HDLC if we have all required fields
            analysis['valid_hdlc'] = True
            
        except Exception as e:
            analysis['errors'].append(f"Parsing error: {str(e)}")
            
        return analysis

    def try_decrypt_frame(self, frame: Dict, hdlc_analysis: Dict) -> List[Dict]:
        """Try multiple decryption approaches"""
        results = []
        
        if not hdlc_analysis['valid_hdlc'] or not hdlc_analysis['encrypted_data']:
            return results
            
        security_control = hdlc_analysis['security_control']
        frame_counter = hdlc_analysis['frame_counter']
        ciphertext = hdlc_analysis['encrypted_data']
        
        # Different approaches to try
        approaches = [
            {
                'name': 'Tom\'s Algorithm (ISKRAAM5)',
                'system_title': b'ISKRAAM5',
                'padding': b'\x00\x00\x02',
                'description': 'Using ISKRAAM5 system title with security suite 2'
            },
            {
                'name': 'Standard DLMS',
                'system_title': b'ISKRAAM5', 
                'padding': b'\x00\x00\x00',
                'description': 'Standard DLMS with ISKRAAM5 system title'
            },
            {
                'name': 'Alternative System Title',
                'system_title': b'ISK00550',
                'padding': b'\x00\x00\x02',
                'description': 'Alternative system title for AM550'
            },
            {
                'name': 'Minimal Nonce',
                'system_title': frame_counter,
                'padding': b'',
                'description': 'Using only frame counter as nonce base'
            },
            {
                'name': 'Extended Counter',
                'system_title': frame_counter + b'\x00\x00',
                'padding': b'\x00\x02',
                'description': 'Extended frame counter approach'
            }
        ]
        
        for approach in approaches:
            try:
                # Construct nonce
                if len(approach['system_title']) == 8:
                    nonce = approach['system_title'] + frame_counter + bytes([security_control]) + approach['padding']
                else:
                    nonce = approach['system_title'] + bytes([security_control]) + approach['padding']
                
                # Try different counter modes
                counter_modes = [
                    ('128-bit from 1', lambda: Counter.new(128, initial_value=1)),
                    ('128-bit from 0', lambda: Counter.new(128, initial_value=0)),
                    ('64-bit from 1', lambda: Counter.new(64, initial_value=1)),
                ]
                
                for mode_name, counter_func in counter_modes:
                    try:
                        ctr = counter_func()
                        cipher = AES.new(self.encryption_key, AES.MODE_CTR, counter=ctr)
                        decrypted = cipher.decrypt(ciphertext)
                        
                        # Analyze decrypted content
                        content_analysis = self.analyze_decrypted_content(decrypted)
                        
                        results.append({
                            'approach': approach['name'],
                            'counter_mode': mode_name,
                            'nonce': nonce.hex(),
                            'nonce_length': len(nonce),
                            'decrypted_hex': decrypted.hex(),
                            'decrypted_bytes': decrypted,
                            'content_analysis': content_analysis,
                            'success': content_analysis['has_patterns']
                        })
                        
                    except Exception as e:
                        results.append({
                            'approach': approach['name'],
                            'counter_mode': mode_name,
                            'error': str(e),
                            'success': False
                        })
                        
            except Exception as e:
                results.append({
                    'approach': approach['name'],
                    'error': str(e),
                    'success': False
                })
                
        return results

    def analyze_decrypted_content(self, decrypted: bytes) -> Dict:
        """Analyze decrypted content for DLMS/COSEM patterns"""
        analysis = {
            'has_patterns': False,
            'patterns_found': [],
            'potential_values': [],
            'ascii_content': None,
            'suspected_type': None
        }
        
        hex_data = decrypted.hex().lower()
        
        # DLMS/COSEM patterns to look for
        dlms_patterns = {
            'COSEM PDU Types': ['c1', 'c4', 'c0', 'c5'],
            'OBIS 1.8.0 (Active Energy+)': ['01080000ff', '010800ff', '0108'],
            'OBIS 1.7.0 (Active Power+)': ['01070000ff', '010700ff', '0107'],
            'OBIS 2.8.0 (Active Energy-)': ['02080000ff', '020800ff', '0208'],
            'Array/Structure Start': ['0201', '0202', '0203', '0204', '0205'],
            'Data Types': ['05', '06', '12', '16', '09'],  # Common DLMS data types
            'Possible Energy Values': ['4000', '4001', '4002', '4003', '4004']  # Around 16384 area
        }
        
        for pattern_name, pattern_list in dlms_patterns.items():
            for pattern in pattern_list:
                if pattern in hex_data:
                    pos = hex_data.find(pattern)
                    analysis['patterns_found'].append({
                        'name': pattern_name,
                        'pattern': pattern,
                        'position': pos,
                        'context': hex_data[max(0, pos-8):pos+16]
                    })
                    analysis['has_patterns'] = True
        
        # Check for ASCII content
        try:
            ascii_text = decrypted.decode('ascii', errors='ignore')
            printable_chars = sum(1 for c in ascii_text if c.isprintable())
            if printable_chars > len(ascii_text) * 0.7 and len(ascii_text) > 3:
                analysis['ascii_content'] = ascii_text
                analysis['has_patterns'] = True
        except:
            pass
            
        # Look for potential energy values around 16300-16500
        # Check various encodings
        target_range = range(16300, 16501)
        
        # Check for little-endian 16-bit values
        for i in range(0, len(decrypted) - 1, 2):
            try:
                value = struct.unpack('<H', decrypted[i:i+2])[0]
                if value in target_range:
                    analysis['potential_values'].append({
                        'value': value,
                        'encoding': 'uint16_le',
                        'position': i,
                        'bytes': decrypted[i:i+2].hex()
                    })
                    analysis['has_patterns'] = True
            except:
                pass
                
        # Check for big-endian 16-bit values
        for i in range(0, len(decrypted) - 1, 2):
            try:
                value = struct.unpack('>H', decrypted[i:i+2])[0]
                if value in target_range:
                    analysis['potential_values'].append({
                        'value': value,
                        'encoding': 'uint16_be',
                        'position': i,
                        'bytes': decrypted[i:i+2].hex()
                    })
                    analysis['has_patterns'] = True
            except:
                pass
                
        # Check for 32-bit values (scaled)
        for i in range(0, len(decrypted) - 3, 4):
            try:
                # Little endian
                value = struct.unpack('<I', decrypted[i:i+4])[0]
                if value // 1000 in target_range:  # Scaled by 1000
                    analysis['potential_values'].append({
                        'value': value / 1000,
                        'raw_value': value,
                        'encoding': 'uint32_le_scaled1000',
                        'position': i,
                        'bytes': decrypted[i:i+4].hex()
                    })
                    analysis['has_patterns'] = True
                    
                # Big endian
                value = struct.unpack('>I', decrypted[i:i+4])[0]
                if value // 1000 in target_range:  # Scaled by 1000
                    analysis['potential_values'].append({
                        'value': value / 1000,
                        'raw_value': value,
                        'encoding': 'uint32_be_scaled1000',
                        'position': i,
                        'bytes': decrypted[i:i+4].hex()
                    })
                    analysis['has_patterns'] = True
            except:
                pass
        
        # Determine suspected content type
        if analysis['patterns_found']:
            cosem_patterns = [p for p in analysis['patterns_found'] if 'COSEM' in p['name']]
            obis_patterns = [p for p in analysis['patterns_found'] if 'OBIS' in p['name']]
            
            if cosem_patterns and obis_patterns:
                analysis['suspected_type'] = 'COSEM_GET_RESPONSE'
            elif obis_patterns:
                analysis['suspected_type'] = 'OBIS_DATA'
            elif cosem_patterns:
                analysis['suspected_type'] = 'COSEM_PDU'
            else:
                analysis['suspected_type'] = 'STRUCTURED_DATA'
        elif analysis['ascii_content']:
            analysis['suspected_type'] = 'ASCII_DATA'
        
        return analysis

    def analyze_all_frames(self) -> Dict:
        """Analyze all loaded frames"""
        results = {
            'total_frames': len(self.frames),
            'valid_hdlc_frames': 0,
            'successful_decryptions': 0,
            'frame_analyses': [],
            'summary': {
                'common_security_controls': {},
                'frame_counter_range': {'min': None, 'max': None},
                'encryption_patterns': {},
                'successful_approaches': {}
            }
        }
        
        print(f"🔍 Analyzing {len(self.frames)} frames...")
        
        for i, frame in enumerate(self.frames):
            print(f"\n{'='*60}")
            print(f"📋 FRAME {i+1} (Line {frame['line']}) - {frame['length']} bytes")
            print(f"{'='*60}")
            
            # HDLC Analysis
            hdlc_analysis = self.analyze_hdlc_structure(frame)
            
            if hdlc_analysis['valid_hdlc']:
                results['valid_hdlc_frames'] += 1
                print("✅ Valid HDLC frame")
                print(f"   🏷️  Frame Format: {hdlc_analysis['frame_format']}")
                print(f"   📏 Frame Length: {hdlc_analysis['length']} bytes")
                print(f"   🎯 Destination: {hdlc_analysis['destination']}")
                print(f"   📍 Source: 0x{hdlc_analysis['source']:02X}")
                print(f"   🎛️  Control: 0x{hdlc_analysis['control']:02X}")
                print(f"   🔐 Security Control: 0x{hdlc_analysis['security_control']:02X}")
                print(f"   🔢 Frame Counter: {hdlc_analysis['frame_counter'].hex()}")
                print(f"   📦 Encrypted Data: {len(hdlc_analysis['encrypted_data'])} bytes")
                
                # Track frame counter range
                frame_counter_int = struct.unpack('>I', hdlc_analysis['frame_counter'])[0]
                if results['summary']['frame_counter_range']['min'] is None:
                    results['summary']['frame_counter_range']['min'] = frame_counter_int
                    results['summary']['frame_counter_range']['max'] = frame_counter_int
                else:
                    results['summary']['frame_counter_range']['min'] = min(
                        results['summary']['frame_counter_range']['min'], frame_counter_int)
                    results['summary']['frame_counter_range']['max'] = max(
                        results['summary']['frame_counter_range']['max'], frame_counter_int)
                
                # Track security controls
                sc = hdlc_analysis['security_control']
                results['summary']['common_security_controls'][sc] = \
                    results['summary']['common_security_controls'].get(sc, 0) + 1
                
            else:
                print("❌ Invalid HDLC frame")
                for error in hdlc_analysis['errors']:
                    print(f"   ⚠️  {error}")
            
            # Try decryption if HDLC is valid
            decryption_results = []
            if hdlc_analysis['valid_hdlc']:
                print(f"\n🔓 ATTEMPTING DECRYPTION...")
                decryption_results = self.try_decrypt_frame(frame, hdlc_analysis)
                
                successful_decryptions = [r for r in decryption_results if r.get('success', False)]
                
                if successful_decryptions:
                    results['successful_decryptions'] += 1
                    print(f"✅ Found {len(successful_decryptions)} successful decryption(s)!")
                    
                    for result in successful_decryptions:
                        approach_key = f"{result['approach']} + {result['counter_mode']}"
                        results['summary']['successful_approaches'][approach_key] = \
                            results['summary']['successful_approaches'].get(approach_key, 0) + 1
                        
                        print(f"\n🎯 SUCCESS: {result['approach']} with {result['counter_mode']}")
                        print(f"   Nonce: {result['nonce']} ({result['nonce_length']} bytes)")
                        print(f"   Decrypted: {result['decrypted_hex'][:40]}...")
                        
                        content = result['content_analysis']
                        if content['suspected_type']:
                            print(f"   📋 Suspected Type: {content['suspected_type']}")
                        
                        if content['patterns_found']:
                            print(f"   🔍 Patterns Found:")
                            for pattern in content['patterns_found'][:3]:  # Show first 3
                                print(f"      • {pattern['name']}: {pattern['pattern']} at pos {pattern['position']}")
                        
                        if content['potential_values']:
                            print(f"   💡 Potential Energy Values:")
                            for value_info in content['potential_values'][:3]:  # Show first 3
                                print(f"      • {value_info['value']} ({value_info['encoding']}) at pos {value_info['position']}")
                        
                        if content['ascii_content']:
                            print(f"   📝 ASCII Content: '{content['ascii_content'][:30]}...'")
                else:
                    print("❌ No successful decryptions found")
                    
            # Store frame analysis
            results['frame_analyses'].append({
                'frame_info': frame,
                'hdlc_analysis': hdlc_analysis,
                'decryption_results': decryption_results
            })
            
        return results

    def print_summary(self, results: Dict) -> None:
        """Print analysis summary"""
        print(f"\n{'='*80}")
        print(f"📊 ANALYSIS SUMMARY")
        print(f"{'='*80}")
        
        print(f"📁 Total Frames: {results['total_frames']}")
        print(f"✅ Valid HDLC Frames: {results['valid_hdlc_frames']}")
        print(f"🔓 Successful Decryptions: {results['successful_decryptions']}")
        
        if results['summary']['common_security_controls']:
            print(f"\n🔐 Security Control Bytes:")
            for sc, count in results['summary']['common_security_controls'].items():
                print(f"   0x{sc:02X}: {count} frames")
                
        fc_range = results['summary']['frame_counter_range']
        if fc_range['min'] is not None:
            print(f"\n🔢 Frame Counter Range: {fc_range['min']} - {fc_range['max']}")
            
        if results['summary']['successful_approaches']:
            print(f"\n🎯 Most Successful Approaches:")
            sorted_approaches = sorted(results['summary']['successful_approaches'].items(), 
                                     key=lambda x: x[1], reverse=True)
            for approach, count in sorted_approaches[:5]:
                print(f"   {approach}: {count} successful decryptions")


def main():
    # Initialize analyzer with customer key
    customer_key = "5913F89BDEDBF557D3A2C85442856C98"
    analyzer = FrameAnalyzer(customer_key)
    
    print("🚀 COMPREHENSIVE ISKRA AM550 FRAME ANALYZER")
    print("=" * 80)
    print(f"🔑 Using Customer Key: {customer_key}")
    
    # Load frames
    analyzer.load_frames_from_file('optimized_frames.log')
    
    # Analyze all frames
    results = analyzer.analyze_all_frames()
    
    # Print summary
    analyzer.print_summary(results)
    
    # Save detailed results
    print(f"\n💾 Detailed results available in the results object")

if __name__ == "__main__":
    main()