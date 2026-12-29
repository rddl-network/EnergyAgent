#!/usr/bin/env python3
"""
Analyze MSB flag (0x96) and investigate frame segmentation patterns
"""

import binascii
from Crypto.Cipher import AES
from Crypto.Util import Counter
import struct
from datetime import datetime

def decrypt_frame(frame_hex, encryption_key):
    """Decrypt frame using working method"""
    try:
        frame_bytes = bytes.fromhex(frame_hex.replace(' ', ''))
        if len(frame_bytes) < 23:
            return None
            
        key = bytes.fromhex(encryption_key)
        frame_counter = frame_bytes[20:22]
        ciphertext = frame_bytes[22:]
        
        system_title = b"ISKRAAM5"
        nonce = system_title + frame_counter + b'\x00\x00' + bytes([0x30]) + b'\x00\x00\x02'
        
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

def analyze_msb_flag(frame_hex):
    """Analyze MSB flag and HDLC control fields"""
    frame_bytes = bytes.fromhex(frame_hex.replace(' ', ''))
    
    if len(frame_bytes) < 22:
        return None
    
    # HDLC control analysis
    control_info = {
        'msb_byte': f"0x{frame_bytes[19]:02x}",
        'msb_binary': f"{frame_bytes[19]:08b}",
        'frame_counter': struct.unpack('>H', frame_bytes[20:22])[0],
        'total_length': len(frame_bytes)
    }
    
    # Interpret MSB flag bits
    msb_byte = frame_bytes[19]
    control_info['msb_interpretation'] = {
        'bit_7_continuation': bool(msb_byte & 0x80),  # More segments bit
        'bit_6_reserved': bool(msb_byte & 0x40),
        'bit_5_4_security_suite': (msb_byte >> 4) & 0x03,
        'bit_3_0_security_policy': msb_byte & 0x0F,
        'full_interpretation': f"Suite {(msb_byte >> 4) & 0x0F}, Policy {msb_byte & 0x0F}"
    }
    
    return control_info

def find_frame_sequences():
    """Look for potential frame sequences based on frame counters and timing"""
    encryption_key = '5913F89BDEDBF557D3A2C85442856C98'
    
    # Read all frames
    with open('../optimized_frames.log', 'r') as f:
        all_frames = [line.strip() for line in f if line.strip()]
    
    frame_data = []
    
    for i, frame_hex in enumerate(all_frames):
        msb_info = analyze_msb_flag(frame_hex)
        if not msb_info:
            continue
            
        # Try to decrypt
        result = decrypt_frame(frame_hex, encryption_key)
        
        frame_info = {
            'index': i + 1,
            'frame_counter': msb_info['frame_counter'],
            'msb_flag': msb_info['msb_byte'],
            'continuation_bit': msb_info['msb_interpretation']['bit_7_continuation'],
            'length': msb_info['total_length'],
            'decrypt_success': result and result['success'],
            'ending': frame_hex.strip()[-2:].upper()
        }
        
        if result and result['success']:
            # Quick analysis of decrypted content
            decrypted = result['decrypted']
            energy_count = 0
            timestamp_count = 0
            
            # Count energy values
            for j in range(len(decrypted) - 1):
                try:
                    val16 = struct.unpack('>H', decrypted[j:j+2])[0]
                    if 15000 <= val16 <= 18000:
                        energy_count += 1
                except:
                    pass
            
            # Count timestamps
            seen_timestamps = set()
            for j in range(len(decrypted) - 3):
                try:
                    timestamp = struct.unpack('>I', decrypted[j:j+4])[0]
                    if 1577836800 < timestamp < 1893456000:
                        seen_timestamps.add(timestamp)
                except:
                    pass
            
            frame_info['energy_count'] = energy_count
            frame_info['timestamp_count'] = len(seen_timestamps)
        else:
            frame_info['energy_count'] = 0
            frame_info['timestamp_count'] = 0
        
        frame_data.append(frame_info)
    
    return frame_data

def analyze_segmentation_patterns(frame_data):
    """Analyze if frames should be combined based on MSB flags"""
    
    print("🔍 MSB FLAG ANALYSIS - FRAME SEGMENTATION")
    print("=" * 55)
    
    print(f"📊 Total frames analyzed: {len(frame_data)}")
    
    # Group by MSB flag value
    msb_groups = {}
    for frame in frame_data:
        msb = frame['msb_flag']
        if msb not in msb_groups:
            msb_groups[msb] = []
        msb_groups[msb].append(frame)
    
    print(f"\n🏷️  MSB FLAG DISTRIBUTION:")
    for msb_value, frames in msb_groups.items():
        continuation_frames = sum(1 for f in frames if f['continuation_bit'])
        print(f"   {msb_value}: {len(frames)} frames ({continuation_frames} with continuation bit set)")
    
    print(f"\n🔍 DETAILED MSB ANALYSIS:")
    print("-" * 30)
    
    # Analyze first few frames in detail
    for i, frame in enumerate(frame_data[:10]):
        continuation = "CONT" if frame['continuation_bit'] else "END "
        decrypt_status = "✅" if frame['decrypt_success'] else "❌"
        
        print(f"Frame {frame['index']:3d}: MSB={frame['msb_flag']} ({continuation}) | "
              f"Counter={frame['frame_counter']:5d} | End={frame['ending']} | "
              f"{decrypt_status} | Energy={frame['energy_count']} | TS={frame['timestamp_count']}")
    
    if len(frame_data) > 10:
        print(f"... ({len(frame_data) - 10} more frames)")
    
    print(f"\n🤔 SEGMENTATION THEORY ANALYSIS:")
    print("-" * 35)
    
    # Check if frames with continuation bit should be combined
    continuation_frames = [f for f in frame_data if f['continuation_bit']]
    end_frames = [f for f in frame_data if not f['continuation_bit']]
    
    print(f"Frames with continuation bit (should have more segments): {len(continuation_frames)}")
    print(f"Frames without continuation bit (final segments): {len(end_frames)}")
    
    # Look for sequential frame counters
    print(f"\n🔢 FRAME COUNTER ANALYSIS:")
    print("-" * 28)
    
    # Sort by frame counter
    sorted_frames = sorted(frame_data, key=lambda x: x['frame_counter'])
    
    sequences = []
    current_sequence = [sorted_frames[0]] if sorted_frames else []
    
    for i in range(1, len(sorted_frames)):
        prev_counter = sorted_frames[i-1]['frame_counter']
        curr_counter = sorted_frames[i]['frame_counter']
        
        # Check if counters are sequential (allowing for some gaps)
        if abs(curr_counter - prev_counter) <= 100:  # Allow small gaps
            current_sequence.append(sorted_frames[i])
        else:
            if len(current_sequence) > 1:
                sequences.append(current_sequence)
            current_sequence = [sorted_frames[i]]
    
    if len(current_sequence) > 1:
        sequences.append(current_sequence)
    
    print(f"Found {len(sequences)} potential frame sequences:")
    for i, seq in enumerate(sequences[:5]):  # Show first 5 sequences
        counters = [f['frame_counter'] for f in seq]
        print(f"  Sequence {i+1}: {len(seq)} frames, counters {min(counters)}-{max(counters)}")
    
    print(f"\n💡 INTERPRETATION:")
    print("-" * 17)
    
    all_continuation = all(f['continuation_bit'] for f in frame_data)
    all_decrypt_individual = sum(1 for f in frame_data if f.get('decrypt_success', False))
    total_energy = sum(f.get('energy_count', 0) for f in frame_data)
    total_timestamps = sum(f.get('timestamp_count', 0) for f in frame_data)
    
    if all_continuation:
        print("🔄 ALL frames have continuation bit set (0x96)")
        print("   → This suggests they are all middle/continuation segments")
        print("   → We might be missing start (0x95?) or end frames")
    else:
        print("🔀 MIXED frame types - some continuation, some end frames")
        print("   → Normal segmentation pattern")
    
    print(f"\n📈 DECRYPTION SUCCESS ANALYSIS:")
    print(f"   Individual frame decryption: {all_decrypt_individual}/{len(frame_data)} frames")
    print(f"   Total energy values found: {total_energy}")
    print(f"   Total timestamps found: {total_timestamps}")
    
    if all_decrypt_individual > len(frame_data) * 0.9:  # >90% success
        print("   ✅ High individual decryption success suggests frames are self-contained")
        print("   ✅ Each frame contains complete DLMS PDUs")
    else:
        print("   ⚠️  Low individual decryption success suggests frames need combining")
    
    return frame_data

def test_frame_combination():
    """Test combining consecutive frames to see if it improves decryption"""
    print(f"\n🔧 TESTING FRAME COMBINATION:")
    print("-" * 32)
    
    encryption_key = '5913F89BDEDBF557D3A2C85442856C98'
    
    with open('../optimized_frames.log', 'r') as f:
        all_frames = [line.strip() for line in f if line.strip()]
    
    # Test combining first few pairs
    for i in range(min(3, len(all_frames) - 1)):
        frame1_hex = all_frames[i]
        frame2_hex = all_frames[i + 1]
        
        # Try to combine by concatenating encrypted portions
        frame1_bytes = bytes.fromhex(frame1_hex.replace(' ', ''))
        frame2_bytes = bytes.fromhex(frame2_hex.replace(' ', ''))
        
        # Extract components
        if len(frame1_bytes) >= 22 and len(frame2_bytes) >= 22:
            # Use frame1's header with combined ciphertext
            combined_ciphertext = frame1_bytes[22:] + frame2_bytes[22:]
            
            # Try decrypting combined
            try:
                key = bytes.fromhex(encryption_key)
                frame_counter = frame1_bytes[20:22]
                system_title = b"ISKRAAM5"
                nonce = system_title + frame_counter + b'\x00\x00' + bytes([0x30]) + b'\x00\x00\x02'
                
                ctr = Counter.new(128, initial_value=1)
                cipher = AES.new(key, AES.MODE_CTR, counter=ctr)
                decrypted_combined = cipher.decrypt(combined_ciphertext)
                
                print(f"Frames {i+1}+{i+2}: Combined decryption length = {len(decrypted_combined)} bytes")
                print(f"   Individual lengths: {len(frame1_bytes[22:])} + {len(frame2_bytes[22:])} = {len(frame1_bytes[22:]) + len(frame2_bytes[22:])}")
                
                # Quick check for meaningful data in combined
                energy_count = 0
                for j in range(len(decrypted_combined) - 1):
                    try:
                        val16 = struct.unpack('>H', decrypted_combined[j:j+2])[0]
                        if 15000 <= val16 <= 18000:
                            energy_count += 1
                    except:
                        pass
                
                print(f"   Combined energy values found: {energy_count}")
                
            except Exception as e:
                print(f"Frames {i+1}+{i+2}: Combined decryption failed - {e}")
    
    print(f"\n🎯 COMBINATION TEST CONCLUSION:")
    print("   If combining doesn't significantly improve results,")
    print("   then frames are likely self-contained despite MSB=0x96")

def main():
    frame_data = find_frame_sequences()
    analyze_segmentation_patterns(frame_data)
    test_frame_combination()

if __name__ == "__main__":
    main()