#!/usr/bin/env python3

"""
Systematic frame structure analysis to find the correct HDLC parsing
for incremental frame progression
"""

import binascii
from typing import Dict, List, Tuple, Any, Optional
from Crypto.Cipher import AES
from Crypto.Util import Counter
import struct
from datetime import datetime

def try_frame_structure_variant(frame_hex: str, structure_config: Dict, encryption_key: str) -> Optional[Dict]:
    """Try a specific frame structure configuration"""
    
    try:
        frame_hex_clean = frame_hex.replace(' ', '')
        frame_bytes = bytes.fromhex(frame_hex_clean)
        
        if len(frame_bytes) < structure_config['min_length']:
            return None
            
        key = bytes.fromhex(encryption_key)
        
        # Extract frame counter based on configuration
        fc_start = structure_config['frame_counter_pos']
        fc_end = fc_start + structure_config['frame_counter_len']
        frame_counter = frame_bytes[fc_start:fc_end]
        
        # Extract security control
        security_control = frame_bytes[structure_config['security_control_pos']]
        
        # Extract ciphertext
        data_start = structure_config['data_start']
        data_end = structure_config['data_end']
        if data_end < 0:
            ciphertext = frame_bytes[data_start:data_end]
        else:
            ciphertext = frame_bytes[data_start:data_end]
        
        # Try decryption with ISKRAAM5 system title
        system_title = b"ISKRAAM5"
        nonce = system_title + frame_counter + bytes([security_control]) + b'\x00\x00\x02'
        
        ctr = Counter.new(128, initial_value=1)
        cipher = AES.new(key, AES.MODE_CTR, counter=ctr)
        decrypted = cipher.decrypt(ciphertext)
        
        # Calculate frame counter as integer
        if structure_config['frame_counter_len'] == 4:
            frame_counter_int = struct.unpack('>I', frame_counter)[0]
        elif structure_config['frame_counter_len'] == 2:
            frame_counter_int = struct.unpack('>H', frame_counter)[0]
        else:
            frame_counter_int = int.from_bytes(frame_counter, 'big')
            
        return {
            'frame_counter': frame_counter.hex(),
            'frame_counter_int': frame_counter_int,
            'security_control': security_control,
            'decrypted': decrypted,
            'decrypted_hex': decrypted.hex(),
            'structure': structure_config['name'],
            'ciphertext_length': len(ciphertext)
        }
        
    except Exception as e:
        return None

def analyze_frame_progression(frames_data: List[Dict]) -> Dict:
    """Analyze if frames show proper incremental progression"""
    
    if not frames_data:
        return {'valid_progression': False, 'score': 0}
    
    score = 0
    max_score = 100
    
    # Check frame counter progression
    frame_counters = [f['frame_counter_int'] for f in frames_data]
    
    # Frame counters should be increasing (or at least varying)
    unique_counters = len(set(frame_counters))
    if unique_counters > len(frame_counters) * 0.5:  # At least 50% unique
        score += 30
    elif unique_counters > 1:
        score += 15
    
    # Check for reasonable frame counter increments
    if len(frame_counters) > 1:
        increments = [frame_counters[i+1] - frame_counters[i] for i in range(len(frame_counters)-1)]
        positive_increments = sum(1 for inc in increments if inc > 0)
        if positive_increments > len(increments) * 0.7:  # 70% positive increments
            score += 25
    
    # Check for reasonable timestamp progression
    timestamps_found = 0
    for frame in frames_data[:10]:  # Check first 10 frames
        decrypted = frame['decrypted']
        
        # Look for Unix timestamps (rough check)
        current_time = datetime.now().timestamp()
        for i in range(len(decrypted) - 3):
            try:
                # Big-endian 32-bit timestamp
                timestamp = struct.unpack('>I', decrypted[i:i+4])[0]
                if 1600000000 <= timestamp <= current_time + 86400:  # Reasonable range
                    timestamps_found += 1
                    break
            except:
                pass
    
    if timestamps_found > len(frames_data[:10]) * 0.3:  # 30% of frames have timestamps
        score += 25
    
    # Check data variety (not all frames should be identical)
    unique_decrypted = len(set(f['decrypted_hex'] for f in frames_data))
    if unique_decrypted > len(frames_data) * 0.5:
        score += 20
    elif unique_decrypted > 1:
        score += 10
    
    return {
        'valid_progression': score > 50,
        'score': score,
        'unique_counters': unique_counters,
        'timestamps_found': timestamps_found,
        'unique_data': unique_decrypted
    }

def find_correct_frame_structure(filename: str, encryption_key: str) -> Dict:
    """Try different frame structure configurations to find the correct one"""
    
    print("🔍 SYSTEMATIC FRAME STRUCTURE ANALYSIS")
    print("=" * 60)
    
    # Different frame structure configurations to try
    structure_variants = [
        {
            'name': 'Original (FC at 12-15)',
            'frame_counter_pos': 12,
            'frame_counter_len': 4,
            'security_control_pos': 16,
            'data_start': 19,
            'data_end': -1,
            'min_length': 20
        },
        {
            'name': 'Alternative 1 (FC at 4-7)',
            'frame_counter_pos': 4,
            'frame_counter_len': 4,
            'security_control_pos': 8,
            'data_start': 11,
            'data_end': -1,
            'min_length': 20
        },
        {
            'name': 'Alternative 2 (FC at 8-11)',
            'frame_counter_pos': 8,
            'frame_counter_len': 4,
            'security_control_pos': 12,
            'data_start': 15,
            'data_end': -1,
            'min_length': 20
        },
        {
            'name': 'Alternative 3 (FC at 6-9)',
            'frame_counter_pos': 6,
            'frame_counter_len': 4,
            'security_control_pos': 10,
            'data_start': 13,
            'data_end': -1,
            'min_length': 20
        },
        {
            'name': 'Alternative 4 (FC at 14-17)',
            'frame_counter_pos': 14,
            'frame_counter_len': 4,
            'security_control_pos': 18,
            'data_start': 21,
            'data_end': -1,
            'min_length': 25
        },
        {
            'name': 'Alternative 5 (FC at 10-13)',
            'frame_counter_pos': 10,
            'frame_counter_len': 4,
            'security_control_pos': 14,
            'data_start': 17,
            'data_end': -1,
            'min_length': 20
        },
        {
            'name': 'Short FC (FC at 12-13, 2 bytes)',
            'frame_counter_pos': 12,
            'frame_counter_len': 2,
            'security_control_pos': 14,
            'data_start': 17,
            'data_end': -1,
            'min_length': 20
        },
        {
            'name': 'Early position (FC at 2-5)',
            'frame_counter_pos': 2,
            'frame_counter_len': 4,
            'security_control_pos': 6,
            'data_start': 9,
            'data_end': -1,
            'min_length': 15
        }
    ]
    
    results = {}
    
    # Load first 10 frames for testing
    test_frames = []
    with open(filename, 'r') as f:
        for i, line in enumerate(f):
            if i >= 10:  # Test with first 10 frames
                break
            line = line.strip()
            if line:
                test_frames.append(line)
    
    print(f"Testing {len(structure_variants)} structure variants with {len(test_frames)} frames")
    
    for variant in structure_variants:
        print(f"\n🧪 TESTING: {variant['name']}")
        
        frames_data = []
        successful_decryptions = 0
        
        for i, frame_hex in enumerate(test_frames):
            result = try_frame_structure_variant(frame_hex, variant, encryption_key)
            if result:
                frames_data.append(result)
                successful_decryptions += 1
        
        if successful_decryptions > 0:
            progression_analysis = analyze_frame_progression(frames_data)
            
            results[variant['name']] = {
                'successful_decryptions': successful_decryptions,
                'progression_score': progression_analysis['score'],
                'valid_progression': progression_analysis['valid_progression'],
                'unique_counters': progression_analysis['unique_counters'],
                'timestamps_found': progression_analysis['timestamps_found'],
                'unique_data': progression_analysis['unique_data'],
                'sample_counters': [f['frame_counter_int'] for f in frames_data[:5]],
                'config': variant
            }
            
            print(f"   ✅ Decryptions: {successful_decryptions}/{len(test_frames)}")
            print(f"   📊 Progression Score: {progression_analysis['score']}/100")
            print(f"   🔢 Unique Counters: {progression_analysis['unique_counters']}")
            print(f"   ⏰ Timestamps Found: {progression_analysis['timestamps_found']}")
            print(f"   🎯 Valid Progression: {progression_analysis['valid_progression']}")
            print(f"   🔢 Sample Counters: {[f['frame_counter_int'] for f in frames_data[:3]]}")
            
        else:
            print(f"   ❌ No successful decryptions")
    
    # Find best configuration
    best_config = None
    best_score = 0
    
    for name, result in results.items():
        if result['valid_progression'] and result['progression_score'] > best_score:
            best_score = result['progression_score']
            best_config = result
    
    if best_config:
        print(f"\n🎯 BEST CONFIGURATION: {best_config['config']['name']}")
        print(f"   Score: {best_config['progression_score']}/100")
        print(f"   Unique Counters: {best_config['unique_counters']}")
        print(f"   Frame Counter Position: {best_config['config']['frame_counter_pos']}-{best_config['config']['frame_counter_pos'] + best_config['config']['frame_counter_len'] - 1}")
        print(f"   Security Control Position: {best_config['config']['security_control_pos']}")
        print(f"   Data Start Position: {best_config['config']['data_start']}")
        
        return best_config['config']
    else:
        print(f"\n❌ No valid configuration found with proper progression")
        return None

def analyze_with_correct_structure(filename: str, encryption_key: str, structure_config: Dict) -> None:
    """Analyze all frames using the correct structure"""
    
    print(f"\n🔍 ANALYZING ALL FRAMES WITH CORRECT STRUCTURE")
    print(f"Structure: {structure_config['name']}")
    print("=" * 60)
    
    frames_data = []
    
    with open(filename, 'r') as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
                
            result = try_frame_structure_variant(line, structure_config, encryption_key)
            if result:
                result['line_number'] = line_num
                frames_data.append(result)
    
    # Sort by frame counter to see progression
    frames_data.sort(key=lambda x: x['frame_counter_int'])
    
    print(f"Successfully decrypted {len(frames_data)} frames")
    
    # Show frame counter progression
    print(f"\n🔢 FRAME COUNTER PROGRESSION:")
    for i, frame in enumerate(frames_data[:10]):
        print(f"   Line {frame['line_number']:3d}: Counter {frame['frame_counter_int']:10d} (0x{frame['frame_counter']:8s})")
    
    if len(frames_data) > 10:
        print(f"   ... ({len(frames_data) - 10} more frames)")
        print(f"   Line {frames_data[-1]['line_number']:3d}: Counter {frames_data[-1]['frame_counter_int']:10d} (0x{frames_data[-1]['frame_counter']:8s})")
    
    # Check for energy value progression
    print(f"\n⚡ LOOKING FOR ENERGY VALUE PROGRESSION:")
    for i, frame in enumerate(frames_data[:5]):
        decrypted = frame['decrypted']
        energy_values = []
        
        # Look for 16-bit values in expected range
        for pos in range(len(decrypted) - 1):
            try:
                value = struct.unpack('>H', decrypted[pos:pos+2])[0]
                if 16000 <= value <= 17000:
                    energy_values.append(f"{value} at pos {pos}")
            except:
                pass
        
        if energy_values:
            print(f"   Line {frame['line_number']}, Counter {frame['frame_counter_int']}: {energy_values[:3]}")

def main():
    encryption_key = "5913F89BDEDBF557D3A2C85442856C98"
    filename = "optimized_frames.log"
    
    # Find the correct frame structure
    correct_structure = find_correct_frame_structure(filename, encryption_key)
    
    if correct_structure:
        # Analyze all frames with the correct structure
        analyze_with_correct_structure(filename, encryption_key, correct_structure)
    else:
        print("\n❌ Could not find a valid frame structure configuration")

if __name__ == "__main__":
    main()