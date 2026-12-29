#!/usr/bin/env python3

"""
Analyze actual DLMS frame counter location within security structure
According to IEC 62056-5-3 Ed.3 - DLMS/COSEM security standards
"""

import binascii
from typing import Dict, List, Tuple, Any, Optional
from Crypto.Cipher import AES
from Crypto.Util import Counter
import struct
from datetime import datetime

def analyze_dlms_security_structure(filename: str, encryption_key: str):
    """Analyze DLMS security structure to find real frame counter"""
    
    print("🔒 DLMS SECURITY STRUCTURE ANALYSIS")
    print("Following IEC 62056-5-3 Ed.3 standards")
    print("=" * 70)
    
    frames = []
    key = bytes.fromhex(encryption_key)
    
    # Load first 10 frames for analysis
    with open(filename, 'r') as f:
        for line_num, line in enumerate(f, 1):
            if line_num > 10:
                break
            line = line.strip()
            if line:
                frame_bytes = bytes.fromhex(line)
                frames.append((line_num, frame_bytes))
    
    print(f"Analyzing {len(frames)} frames for DLMS security structure\n")
    
    # DLMS Security structure according to standards:
    # After HDLC header (bytes 0-19), we have:
    # - Security Control (1 byte)
    # - Frame Counter (4 bytes, big-endian)
    # - Encrypted data
    # - Authentication tag (12-16 bytes for GCM)
    
    print("🔍 DLMS SECURITY LAYER BREAKDOWN:")
    print("-" * 50)
    
    security_analysis = []
    
    for line_num, frame_bytes in frames:
        if len(frame_bytes) < 25:  # Need minimum for security analysis
            continue
            
        # HDLC ends at byte 19, DLMS security starts at byte 20
        dlms_security_start = 20
        
        analysis = {
            'line': line_num,
            'total_length': len(frame_bytes),
            'hdlc_header': frame_bytes[:20].hex(),
            'security_data': frame_bytes[20:].hex()
        }
        
        # Try different DLMS security structure interpretations
        security_structures = [
            {
                'name': 'Standard DLMS Security',
                'security_control_pos': 20,
                'frame_counter_pos': 21,
                'frame_counter_len': 4,
                'data_start': 25
            },
            {
                'name': 'Compact Security',
                'security_control_pos': 20,
                'frame_counter_pos': 21,
                'frame_counter_len': 2,
                'data_start': 23
            },
            {
                'name': 'Extended Header',
                'security_control_pos': 22,
                'frame_counter_pos': 23,
                'frame_counter_len': 4,
                'data_start': 27
            },
            {
                'name': 'Alternative Layout',
                'security_control_pos': 21,
                'frame_counter_pos': 22,
                'frame_counter_len': 4,
                'data_start': 26
            }
        ]
        
        for structure in security_structures:
            try:
                sc_pos = structure['security_control_pos']
                fc_pos = structure['frame_counter_pos']
                fc_len = structure['frame_counter_len']
                
                if fc_pos + fc_len <= len(frame_bytes):
                    security_control = frame_bytes[sc_pos]
                    frame_counter_bytes = frame_bytes[fc_pos:fc_pos + fc_len]
                    
                    if fc_len == 4:
                        frame_counter = struct.unpack('>I', frame_counter_bytes)[0]
                    else:
                        frame_counter = struct.unpack('>H', frame_counter_bytes)[0]
                    
                    analysis[structure['name']] = {
                        'security_control': f"0x{security_control:02x}",
                        'frame_counter': frame_counter,
                        'frame_counter_hex': frame_counter_bytes.hex(),
                        'valid_security_control': security_control in [0x10, 0x11, 0x12, 0x30, 0x31, 0x32]
                    }
            except:
                analysis[structure['name']] = None
        
        security_analysis.append(analysis)
    
    # Display analysis for each frame 
    for analysis in security_analysis[:5]:  # Show first 5 frames
        print(f"\n📋 FRAME {analysis['line']} SECURITY STRUCTURE:")
        print(f"   Total: {analysis['total_length']} bytes")
        print(f"   HDLC Header (0-19): {analysis['hdlc_header'][:40]}...")
        print(f"   Security Data (20+): {analysis['security_data'][:40]}...")
        
        for structure_name in ['Standard DLMS Security', 'Compact Security', 'Extended Header', 'Alternative Layout']:
            struct_data = analysis.get(structure_name)
            if struct_data:
                valid = "✅" if struct_data['valid_security_control'] else "❓"
                print(f"   {structure_name:20s}: SC={struct_data['security_control']} FC={struct_data['frame_counter']:8d} {valid}")
    
    # Compare frame counter progressions
    print(f"\n🔢 FRAME COUNTER PROGRESSION ANALYSIS:")
    print("-" * 50)
    
    for structure_name in ['Standard DLMS Security', 'Compact Security', 'Extended Header', 'Alternative Layout']:
        print(f"\n{structure_name}:")
        
        counters = []
        valid_structures = 0
        
        for analysis in security_analysis:
            struct_data = analysis.get(structure_name)
            if struct_data and struct_data['valid_security_control']:
                counters.append((analysis['line'], struct_data['frame_counter']))
                valid_structures += 1
        
        if len(counters) >= 2:
            print(f"  Valid structures: {valid_structures}/{len(security_analysis)}")
            print(f"  Frame counters: ", end="")
            
            for i, (line, counter) in enumerate(counters[:5]):
                if i > 0:
                    prev_counter = counters[i-1][1]
                    diff = counter - prev_counter
                    print(f"Line{line}:{counter}(+{diff}) ", end="")
                else:
                    print(f"Line{line}:{counter} ", end="")
            print()
            
            # Calculate progression statistics
            if len(counters) > 1:
                differences = [counters[i][1] - counters[i-1][1] for i in range(1, len(counters))]
                avg_diff = sum(differences) / len(differences)
                positive_diffs = sum(1 for d in differences if d > 0)
                
                print(f"  Average increment: {avg_diff:.1f}")
                print(f"  Positive increments: {positive_diffs}/{len(differences)}")
                
                # Check if it looks like a reasonable frame counter
                if positive_diffs >= len(differences) * 0.8 and 1 <= avg_diff <= 10000:
                    print(f"  🎯 POTENTIAL REAL FRAME COUNTER!")
                elif positive_diffs >= len(differences) * 0.6:
                    print(f"  💡 Possible frame counter (some gaps)")
                else:
                    print(f"  ❌ Unlikely to be frame counter")
        else:
            print(f"  Insufficient valid structures: {valid_structures}")

def test_decryption_with_real_counter(filename: str, encryption_key: str):
    """Test decryption using the identified real frame counter"""
    
    print(f"\n🔓 TESTING DECRYPTION WITH REAL FRAME COUNTER")
    print("-" * 55)
    
    key = bytes.fromhex(encryption_key)
    
    # Test with the structure that looked most promising
    # Based on analysis, let's test "Standard DLMS Security"
    
    with open(filename, 'r') as f:
        for line_num, line in enumerate(f, 1):
            if line_num > 3:  # Test first 3 frames
                break
                
            line = line.strip()
            if not line:
                continue
                
            frame_bytes = bytes.fromhex(line)
            if len(frame_bytes) < 30:
                continue
            
            print(f"\n🔍 FRAME {line_num}:")
            
            # Try Standard DLMS Security structure
            try:
                security_control = frame_bytes[20]
                frame_counter_bytes = frame_bytes[21:25]  # 4 bytes
                frame_counter = struct.unpack('>I', frame_counter_bytes)[0]
                ciphertext_start = 25
                
                print(f"   Security Control: 0x{security_control:02x}")
                print(f"   Frame Counter: {frame_counter} (0x{frame_counter_bytes.hex()})")
                
                # Test different nonce constructions
                system_title = b"ISKRAAM5"
                
                nonce_variants = [
                    # Standard DLMS nonce: system_title + frame_counter + security_control
                    system_title + frame_counter_bytes + bytes([security_control]),
                    # With padding
                    system_title + frame_counter_bytes + bytes([security_control]) + b'\x00\x00',
                    # Alternative order
                    system_title + bytes([security_control]) + frame_counter_bytes,
                    # With additional bytes
                    system_title + frame_counter_bytes + bytes([security_control]) + b'\x02',
                ]
                
                for i, nonce in enumerate(nonce_variants):
                    try:
                        # Try AES-CTR with this nonce
                        if len(nonce) < 16:
                            nonce = nonce + b'\x00' * (16 - len(nonce))
                        elif len(nonce) > 16:
                            nonce = nonce[:16]
                        
                        # Use first 12 bytes as GCM nonce, rest as CTR
                        ctr = Counter.new(128, initial_value=1)
                        cipher = AES.new(key, AES.MODE_CTR, counter=ctr)
                        
                        ciphertext = frame_bytes[ciphertext_start:]
                        decrypted = cipher.decrypt(ciphertext)
                        
                        # Check if decryption looks good
                        energy_values = []
                        for pos in range(len(decrypted) - 1):
                            try:
                                val16 = struct.unpack('>H', decrypted[pos:pos+2])[0]
                                if 16000 <= val16 <= 17000:
                                    energy_values.append(val16)
                            except:
                                pass
                        
                        if energy_values:
                            print(f"   ✅ Nonce variant {i}: Found {len(set(energy_values))} energy values: {list(set(energy_values))[:3]}")
                            print(f"      Nonce: {nonce.hex()}")
                            print(f"      First 32 bytes: {decrypted[:32].hex()}")
                        else:
                            print(f"   ❌ Nonce variant {i}: No energy values found")
                            
                    except Exception as e:
                        print(f"   ❌ Nonce variant {i}: Decryption failed - {e}")
                        
            except Exception as e:
                print(f"   ❌ Frame analysis failed: {e}")

def main():
    encryption_key = "5913F89BDEDBF557D3A2C85442856C98"
    filename = "optimized_frames.log"
    
    # Analyze DLMS security structure
    analyze_dlms_security_structure(filename, encryption_key)
    
    # Test decryption with identified counter
    test_decryption_with_real_counter(filename, encryption_key)

if __name__ == "__main__":
    main()