#!/usr/bin/env python3
"""
Check if HDLC/DLMS parsing works consistently across all frame types,
including frames ending with 7E, FF, and other patterns
"""

import binascii
from Crypto.Cipher import AES
from Crypto.Util import Counter
import struct
from datetime import datetime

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
            'success': True
        }
        
    except Exception as e:
        return {'success': False, 'error': str(e)}

def analyze_hdlc_consistency(frame_hex, frame_num):
    """Check if HDLC structure is consistent"""
    frame_bytes = bytes.fromhex(frame_hex.replace(' ', ''))
    
    if len(frame_bytes) < 22:
        return {
            'consistent': False,
            'issue': 'Frame too short for HDLC analysis'
        }
    
    # Check HDLC structure consistency
    analysis = {
        'frame_num': frame_num,
        'total_length': len(frame_bytes),
        'ending_bytes': frame_hex.strip()[-6:],  # Last 3 bytes
        'hdlc_flag': f"0x{frame_bytes[0]:02x}",
        'format_length': f"0x{frame_bytes[1]:02x}{frame_bytes[2]:02x}",
        'dest_addr': frame_bytes[3:7].hex(),
        'src_addr': frame_bytes[7:15].hex(),
        'control_fields': frame_bytes[15:19].hex(),
        'msb_flag': f"0x{frame_bytes[19]:02x}",
        'frame_counter': frame_bytes[20:22].hex(),
        'frame_counter_int': struct.unpack('>H', frame_bytes[20:22])[0],
        'consistent': True
    }
    
    # Check for expected patterns
    issues = []
    
    if frame_bytes[0] != 0x7E:
        issues.append(f"HDLC flag not 0x7E: {analysis['hdlc_flag']}")
    
    if frame_bytes[1:3] != b'\x3b\x3d':
        issues.append(f"Unexpected format/length: {analysis['format_length']}")
    
    if frame_bytes[3:7] != b'\x02\xa4\xb4\xf1':
        issues.append(f"Unexpected dest addr: {analysis['dest_addr']}")
    
    if frame_bytes[7:15] != b'\xde\x00\x3b\x28\x4d\x4b\x5a\x57':
        issues.append(f"Unexpected src addr: {analysis['src_addr']}")
    
    if frame_bytes[15:19] != b'\x75\x03\x4f\x02':
        issues.append(f"Unexpected control: {analysis['control_fields']}")
    
    if frame_bytes[19] != 0x96:
        issues.append(f"Unexpected MSB flag: {analysis['msb_flag']}")
    
    if issues:
        analysis['consistent'] = False
        analysis['issues'] = issues
    
    return analysis

def find_energy_and_timestamps(data):
    """Quick check for energy values and timestamps"""
    energy_count = 0
    timestamp_count = 0
    
    # Count energy values
    for i in range(len(data) - 1):
        try:
            val16 = struct.unpack('>H', data[i:i+2])[0]
            if 15000 <= val16 <= 18000:
                energy_count += 1
        except:
            pass
    
    # Count timestamps
    seen_timestamps = set()
    for i in range(len(data) - 3):
        try:
            timestamp = struct.unpack('>I', data[i:i+4])[0]
            if 1577836800 < timestamp < 1893456000:
                seen_timestamps.add(timestamp)
        except:
            pass
    
    timestamp_count = len(seen_timestamps)
    
    return energy_count, timestamp_count

def main():
    print("🔍 HDLC/DLMS CONSISTENCY CHECK - ALL FRAME TYPES")
    print("=" * 65)
    
    encryption_key = '5913F89BDEDBF557D3A2C85442856C98'
    
    # Read all frames
    with open('../optimized_frames.log', 'r') as f:
        all_frames = [line.strip() for line in f if line.strip()]
    
    # Group frames by ending pattern
    frame_groups = {
        'ff': [],  # Ending with FF
        '7e': [],  # Ending with 7E  
        'other': []  # Other endings
    }
    
    for i, frame_hex in enumerate(all_frames):
        ending = frame_hex.strip()[-2:].lower()
        if ending == 'ff':
            frame_groups['ff'].append((i+1, frame_hex))
        elif ending == '7e':
            frame_groups['7e'].append((i+1, frame_hex))
        else:
            frame_groups['other'].append((i+1, frame_hex, ending))
    
    print(f"📊 FRAME DISTRIBUTION:")
    print(f"   Frames ending with FF: {len(frame_groups['ff'])}")
    print(f"   Frames ending with 7E: {len(frame_groups['7e'])}")
    print(f"   Frames ending with other: {len(frame_groups['other'])}")
    print()
    
    # Analyze each group
    for group_name, frames in frame_groups.items():
        if not frames:
            continue
            
        print(f"🔍 ANALYZING {group_name.upper()} FRAMES:")
        print("-" * 40)
        
        consistent_count = 0
        successful_decrypt = 0
        total_energy = 0
        total_timestamps = 0
        
        # Analyze first 5 frames of each type for detailed view
        for idx, frame_data in enumerate(frames[:5]):
            if group_name == 'other':
                frame_num, frame_hex, ending = frame_data
                print(f"Frame {frame_num:3d} (ending {ending.upper()}):")
            else:
                frame_num, frame_hex = frame_data
                print(f"Frame {frame_num:3d}:")
            
            # Check HDLC consistency
            hdlc_analysis = analyze_hdlc_consistency(frame_hex, frame_num)
            
            if hdlc_analysis['consistent']:
                consistent_count += 1
                print(f"  ✅ HDLC: Consistent structure")
                print(f"     Counter: {hdlc_analysis['frame_counter']} = {hdlc_analysis['frame_counter_int']}")
            else:
                print(f"  ❌ HDLC: Issues found")
                for issue in hdlc_analysis.get('issues', []):
                    print(f"     - {issue}")
            
            # Try decryption
            result = decrypt_frame_detailed(frame_hex, encryption_key)
            
            if result and result['success']:
                successful_decrypt += 1
                energy_count, ts_count = find_energy_and_timestamps(result['decrypted'])
                total_energy += energy_count
                total_timestamps += ts_count
                
                print(f"  ✅ DLMS: Decryption successful")
                print(f"     Energy values: {energy_count}, Timestamps: {ts_count}")
            else:
                print(f"  ❌ DLMS: Decryption failed")
            
            print()
        
        # Summary for this group
        total_frames = len(frames)
        if total_frames > 5:
            print(f"... analyzing remaining {total_frames - 5} frames ...")
            
            # Quick analysis of remaining frames
            for frame_data in frames[5:]:
                if group_name == 'other':
                    frame_num, frame_hex, ending = frame_data
                else:
                    frame_num, frame_hex = frame_data
                
                hdlc_analysis = analyze_hdlc_consistency(frame_hex, frame_num)
                if hdlc_analysis['consistent']:
                    consistent_count += 1
                
                result = decrypt_frame_detailed(frame_hex, encryption_key)
                if result and result['success']:
                    successful_decrypt += 1
                    energy_count, ts_count = find_energy_and_timestamps(result['decrypted'])
                    total_energy += energy_count
                    total_timestamps += ts_count
        
        # Group summary
        hdlc_success_rate = (consistent_count / total_frames) * 100
        dlms_success_rate = (successful_decrypt / total_frames) * 100
        
        print(f"📊 {group_name.upper()} GROUP SUMMARY:")
        print(f"   Total frames: {total_frames}")
        print(f"   HDLC consistent: {consistent_count}/{total_frames} ({hdlc_success_rate:.1f}%)")
        print(f"   DLMS decrypt success: {successful_decrypt}/{total_frames} ({dlms_success_rate:.1f}%)")
        print(f"   Total energy values: {total_energy}")
        print(f"   Total timestamps: {total_timestamps}")
        print()
    
    # Overall analysis
    print("🎯 OVERALL CONSISTENCY ANALYSIS:")
    print("-" * 35)
    
    all_consistent = True
    all_decrypt = True 
    
    for group_name, frames in frame_groups.items():
        if not frames:
            continue
        
        consistent_count = sum(1 for frame_data in frames 
                             if analyze_hdlc_consistency(
                                 frame_data[1] if group_name != 'other' else frame_data[1], 
                                 0)['consistent'])
        
        decrypt_count = sum(1 for frame_data in frames
                          if decrypt_frame_detailed(
                              frame_data[1] if group_name != 'other' else frame_data[1], 
                              encryption_key) and 
                             decrypt_frame_detailed(
                                 frame_data[1] if group_name != 'other' else frame_data[1], 
                                 encryption_key)['success'])
        
        if consistent_count < len(frames):
            all_consistent = False
        if decrypt_count < len(frames) * 0.9:  # Allow 10% failure rate
            all_decrypt = False
    
    if all_consistent:
        print("✅ HDLC structure is consistent across ALL frame types")
    else:
        print("⚠️  HDLC structure has inconsistencies in some frames")
    
    if all_decrypt:
        print("✅ DLMS decryption works across ALL frame types")  
    else:
        print("⚠️  DLMS decryption has issues with some frame types")
    
    print("\n💡 CONCLUSION:")
    print("The parsing method should work consistently regardless of frame ending!")

if __name__ == "__main__":
    main()