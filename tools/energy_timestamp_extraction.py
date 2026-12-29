#!/usr/bin/env python3
"""
Extract and display all energy values with their timestamps from all frames
"""

import binascii
from Crypto.Cipher import AES
from Crypto.Util import Counter
import struct
from datetime import datetime
import json

def decrypt_frame(frame_hex, encryption_key):
    """Decrypt frame using our proven AES-CTR method"""
    try:
        frame_bytes = bytes.fromhex(frame_hex.replace(' ', ''))
        if len(frame_bytes) < 23:
            return None
            
        key = bytes.fromhex(encryption_key)
        frame_counter = frame_bytes[20:22]  # 2-byte frame counter
        ciphertext = frame_bytes[22:-3]     # Encrypted data (exclude FCS and end flag)
        
        # Construct nonce (proven working method)
        system_title = b"ISKRAAM5"
        nonce = system_title + frame_counter + b'\x00\x00' + bytes([0x30]) + b'\x00\x00\x02'
        
        # Decrypt using AES-CTR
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

def extract_energy_and_timestamps(decrypted_data, frame_counter):
    """Extract energy values and timestamps from decrypted data"""
    results = {
        'frame_counter': frame_counter,
        'energy_values': [],
        'timestamps': [],
        'raw_data_hex': decrypted_data.hex()
    }
    
    # Extract energy values (15000-18000 kWh range)
    for i in range(len(decrypted_data) - 1):
        try:
            # 16-bit big-endian values
            val16 = struct.unpack('>H', decrypted_data[i:i+2])[0]
            if 15000 <= val16 <= 18000:
                results['energy_values'].append({
                    'position': i,
                    'value_kwh': val16,
                    'value_hex': decrypted_data[i:i+2].hex(),
                    'type': '16-bit'
                })
        except:
            pass
    
    # Also check for 32-bit energy values (in Wh, divide by 1000)
    for i in range(len(decrypted_data) - 3):
        try:
            val32 = struct.unpack('>I', decrypted_data[i:i+4])[0]
            if 15000000 <= val32 <= 18000000:  # 15-18 million Wh = 15000-18000 kWh
                results['energy_values'].append({
                    'position': i,
                    'value_kwh': val32 // 1000,
                    'value_hex': decrypted_data[i:i+4].hex(),
                    'type': '32-bit'
                })
        except:
            pass
    
    # Extract timestamps (Unix timestamps 2020-2030)
    for i in range(len(decrypted_data) - 3):
        try:
            timestamp = struct.unpack('>I', decrypted_data[i:i+4])[0]
            if 1577836800 < timestamp < 1893456000:  # 2020-01-01 to 2030-01-01
                dt = datetime.fromtimestamp(timestamp)
                results['timestamps'].append({
                    'position': i,
                    'timestamp': timestamp,
                    'datetime': dt.strftime('%Y-%m-%d %H:%M:%S'),
                    'hex': decrypted_data[i:i+4].hex()
                })
        except:
            pass
    
    # Remove duplicate timestamps (same timestamp at different positions)
    seen_timestamps = set()
    unique_timestamps = []
    for ts in results['timestamps']:
        if ts['timestamp'] not in seen_timestamps:
            seen_timestamps.add(ts['timestamp'])
            unique_timestamps.append(ts)
    results['timestamps'] = unique_timestamps
    
    return results

def analyze_all_frames():
    """Analyze all frames and extract energy values with timestamps"""
    encryption_key = '5913F89BDEDBF557D3A2C85442856C98'
    
    with open('../optimized_frames.log', 'r') as f:
        all_frames = [line.strip() for line in f if line.strip()]
    
    print("🔋 EXTRACTING ENERGY VALUES AND TIMESTAMPS FROM ALL FRAMES")
    print("=" * 62)
    print(f"Total frames to process: {len(all_frames)}")
    print()
    
    all_results = []
    total_energy_values = 0
    total_timestamps = 0
    successful_frames = 0
    
    # Process each frame
    for i, frame_hex in enumerate(all_frames):
        decrypt_result = decrypt_frame(frame_hex, encryption_key)
        
        if decrypt_result and decrypt_result['success']:
            frame_data = extract_energy_and_timestamps(
                decrypt_result['decrypted'], 
                decrypt_result['frame_counter']
            )
            all_results.append(frame_data)
            successful_frames += 1
            total_energy_values += len(frame_data['energy_values'])
            total_timestamps += len(frame_data['timestamps'])
        else:
            print(f"❌ Frame {i+1}: Decryption failed")
    
    print(f"✅ Successfully processed: {successful_frames}/{len(all_frames)} frames")
    print(f"📊 Total energy values found: {total_energy_values}")
    print(f"📅 Total unique timestamps found: {total_timestamps}")
    print()
    
    return all_results

def display_results(all_results):
    """Display energy values and timestamps in a structured format"""
    print("📋 DETAILED ENERGY VALUES AND TIMESTAMPS")
    print("=" * 45)
    
    # Collect all energy values with timestamps
    energy_data = []
    all_timestamps = []
    
    for frame_data in all_results:
        frame_counter = frame_data['frame_counter']
        
        # Add timestamps for this frame
        for ts in frame_data['timestamps']:
            all_timestamps.append({
                'frame_counter': frame_counter,
                'timestamp': ts['timestamp'],
                'datetime': ts['datetime'],
                'position': ts['position']
            })
        
        # Add energy values for this frame
        for energy in frame_data['energy_values']:
            energy_entry = {
                'frame_counter': frame_counter,
                'energy_kwh': energy['value_kwh'],
                'position': energy['position'],
                'type': energy['type'],
                'timestamps_in_frame': [ts['datetime'] for ts in frame_data['timestamps']]
            }
            energy_data.append(energy_entry)
    
    # Sort timestamps chronologically
    all_timestamps.sort(key=lambda x: x['timestamp'])
    
    # Display timestamps
    print("📅 ALL TIMESTAMPS (Chronological Order):")
    print("-" * 42)
    for i, ts in enumerate(all_timestamps):
        print(f"{i+1:3d}. {ts['datetime']} | Frame {ts['frame_counter']:5d} | Pos {ts['position']:2d}")
    
    print(f"\n⚡ ALL ENERGY VALUES:")
    print("-" * 22)
    
    # Sort energy values by value
    energy_data.sort(key=lambda x: x['energy_kwh'])
    
    for i, energy in enumerate(energy_data):
        timestamps_str = ', '.join(energy['timestamps_in_frame'][:2])  # Show first 2 timestamps
        if len(energy['timestamps_in_frame']) > 2:
            timestamps_str += f" (+{len(energy['timestamps_in_frame'])-2} more)"
        
        print(f"{i+1:3d}. {energy['energy_kwh']:5d} kWh | Frame {energy['frame_counter']:5d} | "
              f"Pos {energy['position']:2d} | {energy['type']:6s} | {timestamps_str}")
    
    # Energy progression analysis
    print(f"\n📈 ENERGY PROGRESSION ANALYSIS:")
    print("-" * 32)
    
    unique_energies = sorted(list(set(e['energy_kwh'] for e in energy_data)))
    print(f"Energy range: {min(unique_energies)} - {max(unique_energies)} kWh")
    print(f"Total span: {max(unique_energies) - min(unique_energies)} kWh")
    print(f"Unique energy values: {len(unique_energies)}")
    
    if len(unique_energies) > 1:
        differences = [unique_energies[i+1] - unique_energies[i] for i in range(len(unique_energies)-1)]
        avg_increment = sum(differences) / len(differences)
        print(f"Average increment: {avg_increment:.1f} kWh")
    
    # Time analysis
    print(f"\n📊 TIMESTAMP ANALYSIS:")
    print("-" * 23)
    
    if all_timestamps:
        earliest = min(ts['timestamp'] for ts in all_timestamps)
        latest = max(ts['timestamp'] for ts in all_timestamps)
        span_days = (latest - earliest) / (24 * 3600)
        
        print(f"Time span: {datetime.fromtimestamp(earliest).strftime('%Y-%m-%d')} to "
              f"{datetime.fromtimestamp(latest).strftime('%Y-%m-%d')}")
        print(f"Duration: {span_days:.1f} days")
        print(f"Timestamps per day: {len(all_timestamps) / max(span_days, 1):.1f}")

def create_summary_report(all_results):
    """Create a summary report"""
    print(f"\n📄 SUMMARY REPORT")
    print("=" * 18)
    
    # Frame-by-frame summary
    print("Frame-by-frame breakdown:")
    for i, frame_data in enumerate(all_results[:10]):  # Show first 10 frames
        energy_count = len(frame_data['energy_values'])
        timestamp_count = len(frame_data['timestamps'])
        energies = [e['value_kwh'] for e in frame_data['energy_values']]
        energy_str = f"{min(energies)}-{max(energies)}" if energies else "None"
        
        print(f"  Frame {i+1:2d} (Counter {frame_data['frame_counter']:5d}): "
              f"{energy_count} energies ({energy_str} kWh), {timestamp_count} timestamps")
    
    if len(all_results) > 10:
        print(f"  ... and {len(all_results) - 10} more frames")
    
    # Save detailed data to JSON
    output_data = {
        'extraction_summary': {
            'total_frames_processed': len(all_results),
            'total_energy_values': sum(len(f['energy_values']) for f in all_results),
            'total_timestamps': sum(len(f['timestamps']) for f in all_results),
            'extraction_datetime': datetime.now().isoformat()
        },
        'frame_details': all_results
    }
    
    with open('energy_extraction_results.json', 'w') as f:
        json.dump(output_data, f, indent=2, default=str)
    
    print(f"\n💾 Detailed results saved to: energy_extraction_results.json")

def main():
    all_results = analyze_all_frames()
    display_results(all_results)
    create_summary_report(all_results)

if __name__ == "__main__":
    main()