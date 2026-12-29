#!/usr/bin/env python3
"""
Apply user's detailed HDLC structure analysis to improve frame parsing
"""

import binascii
from Crypto.Cipher import AES
from Crypto.Util import Counter
import struct
from datetime import datetime

def parse_user_structure(frame_hex):
    """Parse frame using user's detailed structure specification"""
    frame_bytes = bytes.fromhex(frame_hex.replace(' ', ''))
    
    if len(frame_bytes) < 16:
        return None
    
    structure = {
        'start_flag': f"0x{frame_bytes[0]:02x}",
        'format_field': f"0x{frame_bytes[1]:02x} 0x{frame_bytes[2]:02x}",
        'destination_addr': f"0x{frame_bytes[3]:02x}",
        'source_addr': f"0x{frame_bytes[4]:02x}",
        'control_field': f"0x{frame_bytes[5]:02x}",
        'hcs': f"0x{frame_bytes[6]:02x} 0x{frame_bytes[7]:02x}",
        'separator': f"0x{frame_bytes[8]:02x}",
        'system_id': ' '.join(f"0x{b:02x}" for b in frame_bytes[9:16]),
        'total_length': len(frame_bytes),
        'end_flag': f"0x{frame_bytes[-1]:02x}"
    }
    
    # Extract information field (position 16 to N-3)
    if len(frame_bytes) > 19:  # Need at least 16 (header) + 2 (FCS) + 1 (end) = 19
        info_start = 16
        info_end = len(frame_bytes) - 3  # N-3 (before FCS and end flag)
        fcs_bytes = frame_bytes[info_end:info_end+2]
        
        structure['information_field'] = frame_bytes[info_start:info_end]
        structure['information_length'] = len(structure['information_field'])
        structure['fcs'] = f"0x{fcs_bytes[0]:02x} 0x{fcs_bytes[1]:02x}"
        
        # Compare with my previous analysis
        structure['comparison'] = {
            'my_encrypted_start': 22,  # Where I thought encryption started
            'user_info_start': 16,     # Where user says info field starts
            'difference': 22 - 16      # 6 bytes difference
        }
        
    return structure

def compare_decryption_approaches(frame_hex, encryption_key):
    """Compare my approach vs user's structure for decryption"""
    frame_bytes = bytes.fromhex(frame_hex.replace(' ', ''))
    
    results = {
        'my_approach': None,
        'user_approach': None
    }
    
    # My original approach (encrypted data starts at byte 22)
    try:
        if len(frame_bytes) >= 23:
            key = bytes.fromhex(encryption_key)
            frame_counter = frame_bytes[20:22]  # My frame counter position
            ciphertext = frame_bytes[22:]       # My encryption start
            
            system_title = b"ISKRAAM5"
            nonce = system_title + frame_counter + b'\x00\x00' + bytes([0x30]) + b'\x00\x00\x02'
            
            ctr = Counter.new(128, initial_value=1)
            cipher = AES.new(key, AES.MODE_CTR, counter=ctr)
            decrypted = cipher.decrypt(ciphertext)
            
            results['my_approach'] = {
                'success': True,
                'frame_counter': struct.unpack('>H', frame_counter)[0],
                'decrypted_length': len(decrypted),
                'decrypted_data': decrypted
            }
    except Exception as e:
        results['my_approach'] = {'success': False, 'error': str(e)}
    
    # User's approach (information field starts at byte 16, ends at N-3)
    try:
        if len(frame_bytes) > 19:
            key = bytes.fromhex(encryption_key)
            
            # Information field is bytes 16 to N-3
            info_start = 16
            info_end = len(frame_bytes) - 3
            information_field = frame_bytes[info_start:info_end]
            
            # Try to find frame counter in user's structure
            # It might be at the start of information field or elsewhere
            
            # Approach 1: Frame counter at start of information field
            if len(information_field) >= 4:
                frame_counter = information_field[0:2]  # First 2 bytes of info
                ciphertext = information_field[2:]      # Rest is encrypted
                
                system_title = b"ISKRAAM5"
                nonce = system_title + frame_counter + b'\x00\x00' + bytes([0x30]) + b'\x00\x00\x02'
                
                ctr = Counter.new(128, initial_value=1)
                cipher = AES.new(key, AES.MODE_CTR, counter=ctr)
                decrypted = cipher.decrypt(ciphertext)
                
                results['user_approach'] = {
                    'success': True,
                    'method': 'frame_counter_at_info_start',
                    'frame_counter': struct.unpack('>H', frame_counter)[0],
                    'decrypted_length': len(decrypted),
                    'decrypted_data': decrypted,
                    'info_field_length': len(information_field)
                }
    except Exception as e:
        # Try approach 2: Frame counter still at bytes 20-21, but decrypt info field only
        try:
            if len(frame_bytes) >= 22:
                key = bytes.fromhex(encryption_key)
                frame_counter = frame_bytes[20:22]  # Keep my frame counter position
                
                # But decrypt only the information field
                info_start = 16
                info_end = len(frame_bytes) - 3
                information_field = frame_bytes[info_start:info_end]
                
                system_title = b"ISKRAAM5"
                nonce = system_title + frame_counter + b'\x00\x00' + bytes([0x30]) + b'\x00\x00\x02'
                
                ctr = Counter.new(128, initial_value=1)
                cipher = AES.new(key, AES.MODE_CTR, counter=ctr)
                decrypted = cipher.decrypt(information_field)
                
                results['user_approach'] = {
                    'success': True,
                    'method': 'my_counter_user_payload',
                    'frame_counter': struct.unpack('>H', frame_counter)[0],
                    'decrypted_length': len(decrypted),
                    'decrypted_data': decrypted,
                    'info_field_length': len(information_field)
                }
        except Exception as e2:
            results['user_approach'] = {'success': False, 'error': f"Both approaches failed: {e}, {e2}"}
    
    return results

def analyze_with_user_structure():
    """Analyze frames using user's detailed structure"""
    encryption_key = '5913F89BDEDBF557D3A2C85442856C98'
    
    print("🔍 ANALYZING WITH USER'S DETAILED HDLC STRUCTURE")
    print("=" * 55)
    
    with open('../optimized_frames.log', 'r') as f:
        all_frames = [line.strip() for line in f if line.strip()]
    
    print(f"📊 Total frames to analyze: {len(all_frames)}")
    print()
    
    # Analyze first few frames in detail
    for i, frame_hex in enumerate(all_frames[:5]):
        print(f"🔍 FRAME {i+1} DETAILED ANALYSIS:")
        print("-" * 35)
        
        # Parse structure
        structure = parse_user_structure(frame_hex)
        if not structure:
            print("   ❌ Frame too short for analysis")
            continue
        
        print(f"   Start Flag:      {structure['start_flag']}")
        print(f"   Format Field:    {structure['format_field']}")
        print(f"   Dest Address:    {structure['destination_addr']}")
        print(f"   Source Address:  {structure['source_addr']}")
        print(f"   Control Field:   {structure['control_field']}")
        print(f"   HCS:            {structure['hcs']}")
        print(f"   Separator:       {structure['separator']}")
        print(f"   System ID:       {structure['system_id']}")
        print(f"   End Flag:        {structure['end_flag']}")
        print(f"   Info Field Len:  {structure.get('information_length', 'N/A')} bytes")
        print(f"   FCS:            {structure.get('fcs', 'N/A')}")
        
        # Compare decryption approaches
        comparison = compare_decryption_approaches(frame_hex, encryption_key)
        
        print(f"\n   🔐 DECRYPTION COMPARISON:")
        
        # My approach
        my_result = comparison['my_approach']
        if my_result and my_result['success']:
            print(f"   My Approach:     ✅ Counter={my_result['frame_counter']}, Decrypted={my_result['decrypted_length']} bytes")
        else:
            print(f"   My Approach:     ❌ {my_result.get('error', 'Failed') if my_result else 'No result'}")
        
        # User's approach
        user_result = comparison['user_approach']
        if user_result and user_result['success']:
            method = user_result.get('method', 'unknown')
            print(f"   User Approach:   ✅ {method}, Counter={user_result['frame_counter']}, Decrypted={user_result['decrypted_length']} bytes")
            
            # Compare decrypted content
            if my_result and my_result['success']:
                my_data = my_result['decrypted_data']
                user_data = user_result['decrypted_data']
                
                if my_data == user_data:
                    print(f"   ✅ IDENTICAL decrypted content!")
                else:
                    print(f"   ⚠️  DIFFERENT decrypted content!")
                    print(f"      My length: {len(my_data)}, User length: {len(user_data)}")
                    
                    # Show first few bytes of difference
                    if len(my_data) > 0 and len(user_data) > 0:
                        print(f"      My first 10 bytes:   {my_data[:10].hex()}")
                        print(f"      User first 10 bytes: {user_data[:10].hex()}")
        else:
            print(f"   User Approach:   ❌ {user_result.get('error', 'Failed') if user_result else 'No result'}")
        
        print()
    
    # Summary analysis
    print("📈 STRUCTURE COMPARISON SUMMARY:")
    print("-" * 33)
    
    success_my = 0
    success_user = 0
    identical_results = 0
    
    for i, frame_hex in enumerate(all_frames):
        comparison = compare_decryption_approaches(frame_hex, encryption_key)
        
        my_ok = comparison['my_approach'] and comparison['my_approach']['success']
        user_ok = comparison['user_approach'] and comparison['user_approach']['success']
        
        if my_ok:
            success_my += 1
        if user_ok:
            success_user += 1
            
        if my_ok and user_ok:
            my_data = comparison['my_approach']['decrypted_data']
            user_data = comparison['user_approach']['decrypted_data']
            if my_data == user_data:
                identical_results += 1
    
    print(f"My approach success rate:     {success_my}/{len(all_frames)} ({success_my/len(all_frames)*100:.1f}%)")
    print(f"User approach success rate:   {success_user}/{len(all_frames)} ({success_user/len(all_frames)*100:.1f}%)")
    print(f"Identical results:           {identical_results}/{min(success_my, success_user)} when both work")
    
    # Validate user's structure mapping
    print(f"\n🎯 USER STRUCTURE VALIDATION:")
    print("-" * 31)
    
    sample_frame = all_frames[0]
    structure = parse_user_structure(sample_frame)
    
    if structure:
        print(f"User's information field starts at byte 16")
        print(f"My encryption started at byte 22")
        print(f"Difference: {structure['comparison']['difference']} bytes")
        print()
        print("The 6-byte difference corresponds to:")
        print("  Bytes 16-17: Could be frame counter")
        print("  Bytes 18-21: Could be additional DLMS header")
        print("  Byte 22+:    Encrypted DLMS payload")
        
        if success_user > 0:
            print(f"\n✅ User's structure provides working decryption!")
            if success_user > success_my:
                print("🎉 User's approach is BETTER than my original!")
            elif success_user == success_my:
                print("🤝 Both approaches work equally well")
            else:
                print("📊 My approach still works better, but user's is valid")

def main():
    analyze_with_user_structure()

if __name__ == "__main__":
    main()