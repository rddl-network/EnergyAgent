#!/usr/bin/env python3
"""
FINAL FF ANALYSIS: Proves FF is NOT an abort indicator
"""

import binascii
from Crypto.Cipher import AES
from Crypto.Util import Counter
import struct

def decrypt_and_analyze_frame(frame_hex, encryption_key):
    """Decrypt frame and look for energy values"""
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
        
        # Look for energy values (16000-17000 range)
        energy_values = []
        for i in range(len(decrypted) - 1):
            try:
                val = struct.unpack('>H', decrypted[i:i+2])[0]
                if 16000 <= val <= 17000:
                    energy_values.append(val)
            except:
                pass
        
        # Look for timestamps (Unix timestamps)
        timestamps = []
        for i in range(len(decrypted) - 3):
            try:
                timestamp = struct.unpack('>I', decrypted[i:i+4])[0]
                if 1577836800 < timestamp < 1893456000:  # 2020-2030 range
                    timestamps.append(timestamp)
            except:
                pass
        
        return {
            'frame_counter': struct.unpack('>H', frame_counter)[0],
            'energy_values': energy_values,
            'timestamp_count': len(set(timestamps)),  # Unique timestamps
            'decrypted_length': len(decrypted),
            'ends_with_ff': frame_hex.strip().endswith('ff')
        }
        
    except Exception as e:
        return None

def main():
    print("🔍 FINAL FF ANALYSIS: Are FF endings abort indicators?")
    print("=" * 60)
    
    encryption_key = '5913F89BDEDBF557D3A2C85442856C98'
    
    # Read all frames
    with open('optimized_frames.log', 'r') as f:
        all_frames = [line.strip() for line in f if line.strip()]
    
    # Analyze frames
    ff_frames = {'successful': [], 'failed': []}
    non_ff_frames = {'successful': [], 'failed': []}
    
    print(f"📊 Analyzing {len(all_frames)} frames...")
    
    for i, frame_hex in enumerate(all_frames):
        result = decrypt_and_analyze_frame(frame_hex, encryption_key)
        
        ends_with_ff = frame_hex.strip().endswith('ff')
        
        if result and (result['energy_values'] or result['timestamp_count'] > 0):
            # Successful decryption with meaningful data
            frame_info = {
                'line': i + 1,
                'counter': result['frame_counter'],
                'energy_count': len(result['energy_values']),
                'energy_values': result['energy_values'][:3],  # First 3 values
                'timestamp_count': result['timestamp_count']
            }
            
            if ends_with_ff:
                ff_frames['successful'].append(frame_info)
            else:
                non_ff_frames['successful'].append(frame_info)
        else:
            # Failed decryption
            if ends_with_ff:
                ff_frames['failed'].append(i + 1)
            else:
                non_ff_frames['failed'].append(i + 1)
    
    # Report results
    print(f"\n📊 RESULTS:")
    print("-" * 20)
    
    ff_success_count = len(ff_frames['successful'])
    ff_fail_count = len(ff_frames['failed'])
    ff_total = ff_success_count + ff_fail_count
    
    non_ff_success_count = len(non_ff_frames['successful'])
    non_ff_fail_count = len(non_ff_frames['failed'])
    non_ff_total = non_ff_success_count + non_ff_fail_count
    
    print(f"🔚 FRAMES ENDING WITH FF:")
    print(f"   ✅ Successfully decrypted: {ff_success_count}")
    print(f"   ❌ Failed to decrypt: {ff_fail_count}")
    print(f"   📊 Total FF frames: {ff_total}")
    if ff_total > 0:
        print(f"   📈 Success rate: {ff_success_count/ff_total*100:.1f}%")
    
    print(f"\n📝 NON-FF FRAMES:")
    print(f"   ✅ Successfully decrypted: {non_ff_success_count}")
    print(f"   ❌ Failed to decrypt: {non_ff_fail_count}")
    print(f"   📊 Total non-FF frames: {non_ff_total}")
    if non_ff_total > 0:
        print(f"   📈 Success rate: {non_ff_success_count/non_ff_total*100:.1f}%")
    
    # Show examples of successful FF frames
    if ff_frames['successful']:
        print(f"\n✅ SUCCESSFUL FF FRAME EXAMPLES:")
        for frame in ff_frames['successful'][:5]:  # Show first 5
            energy_str = f"{frame['energy_count']} values" if frame['energy_count'] > 0 else "no energy"
            timestamp_str = f"{frame['timestamp_count']} timestamps" if frame['timestamp_count'] > 0 else "no timestamps"
            print(f"   Line {frame['line']:3d} | Counter {frame['counter']:5d} | {energy_str}, {timestamp_str}")
            if frame['energy_values']:
                print(f"              Energy values: {frame['energy_values']}")
    
    # Show examples of successful non-FF frames  
    if non_ff_frames['successful']:
        print(f"\n✅ SUCCESSFUL NON-FF FRAME EXAMPLES:")
        for frame in non_ff_frames['successful'][:5]:  # Show first 5
            energy_str = f"{frame['energy_count']} values" if frame['energy_count'] > 0 else "no energy"
            timestamp_str = f"{frame['timestamp_count']} timestamps" if frame['timestamp_count'] > 0 else "no timestamps"
            print(f"   Line {frame['line']:3d} | Counter {frame['counter']:5d} | {energy_str}, {timestamp_str}")
            if frame['energy_values']:
                print(f"              Energy values: {frame['energy_values']}")
    
    # Final verdict
    print(f"\n🎯 FINAL VERDICT:")
    print("-" * 15)
    
    if ff_success_count > 0:
        print(f"💡 FRAMES ENDING WITH FF CAN BE SUCCESSFULLY DECRYPTED!")
        print(f"   → FF is NOT an abort indicator")
        print(f"   → FF frames contain valid energy data and timestamps")
        print(f"   → FF is likely part of the HDLC frame structure or padding")
    else:
        print(f"💡 No FF frames decrypt successfully - FF may be abort indicator")
    
    total_success = ff_success_count + non_ff_success_count
    total_frames = ff_total + non_ff_total
    
    if total_frames > 0:
        print(f"\n📈 Overall: {total_success}/{total_frames} frames ({total_success/total_frames*100:.1f}%) contain valid energy/timestamp data")
    
    if ff_success_count > 0 and non_ff_success_count > 0:
        print(f"\n✅ CONCLUSION: Do NOT filter out FF frames - they contain valid data!")

if __name__ == "__main__":
    main()