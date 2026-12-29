#!/usr/bin/env python3

"""
Interactive frame analyzer and test frame collector for Iskra AM550
Use this to test additional frames and find the ones containing your target values
"""

import binascii
import struct
from typing import Dict, List, Tuple, Any, Optional
from Crypto.Cipher import AES
from Crypto.Util import Counter

def decrypt_iskra_frame(frame_hex: str) -> bytes:
    """Decrypt using confirmed working method"""
    
    frame_bytes = bytes.fromhex(frame_hex)
    security_control = frame_bytes[1]
    frame_counter = frame_bytes[2:6]
    ciphertext = frame_bytes[6:-2]
    
    encryption_key = bytes.fromhex("5913F89BDEDBF557D3A2C85442856C98")
    system_title = b"ISKRAAM5"
    
    nonce = system_title + frame_counter + bytes([security_control]) + b'\x00\x00\x02'
    
    ctr = Counter.new(128, initial_value=1)
    cipher = AES.new(encryption_key, AES.MODE_CTR, counter=ctr)
    
    return cipher.decrypt(ciphertext)

def quick_analysis(frame_hex: str, frame_name: str = "Frame") -> Dict:
    """Quick analysis of a frame to see if it contains target values"""
    
    print(f"\n🔍 QUICK ANALYSIS: {frame_name}")
    print(f"Frame: {frame_hex[:40]}...")
    
    try:
        decrypted = decrypt_iskra_frame(frame_hex)
        print(f"✅ Decryption successful ({len(decrypted)} bytes)")
        print(f"Decrypted: {decrypted.hex()}")
        
        results = {
            'frame_hex': frame_hex,
            'decrypted_hex': decrypted.hex(),
            'length': len(decrypted),
            'target_16384_matches': [],
            'target_012_matches': [],
            'interesting_values': []
        }
        
        # Look for 16384 and nearby values
        for i in range(len(decrypted) - 1):
            value16 = struct.unpack('>H', decrypted[i:i+2])[0]
            if 16000 <= value16 <= 17000:  # Range around 16384
                results['interesting_values'].append(f"16-bit at {i}: {value16}")
                if abs(value16 - 16384) < 50:
                    results['target_16384_matches'].append(f"CLOSE MATCH at {i}: {value16}")
                    print(f"   🎯 Close to 16384: {value16} at byte {i}")
        
        for i in range(len(decrypted) - 3):
            value32 = struct.unpack('>I', decrypted[i:i+4])[0]
            if 16000 <= value32 <= 17000:  # Range around 16384
                results['interesting_values'].append(f"32-bit at {i}: {value32}")
                if abs(value32 - 16384) < 50:
                    results['target_16384_matches'].append(f"EXACT MATCH at {i}: {value32}")
                    print(f"   🎯 Close to 16384: {value32} at byte {i}")
        
        # Look for 0.12 as float
        for i in range(len(decrypted) - 3):
            try:
                value_float = struct.unpack('>f', decrypted[i:i+4])[0]
                if abs(value_float - 0.12) < 0.01:
                    results['target_012_matches'].append(f"FLOAT MATCH at {i}: {value_float}")
                    print(f"   🎯 Close to 0.12: {value_float} at byte {i}")
            except:
                pass
        
        # Look for 0.12 as scaled integer
        for scale in [100, 1000, 10000]:
            target_scaled = int(0.12 * scale)
            for i in range(len(decrypted) - 1):
                value16 = struct.unpack('>H', decrypted[i:i+2])[0]
                if value16 == target_scaled:
                    actual_val = value16 / scale
                    results['target_012_matches'].append(f"SCALED MATCH at {i}: {value16} = {actual_val}")
                    print(f"   🎯 Scaled 0.12: {value16} (/{scale}) = {actual_val} at byte {i}")
        
        # Summary
        total_matches = len(results['target_16384_matches']) + len(results['target_012_matches'])
        print(f"   📊 Target matches: {total_matches}")
        
        if total_matches > 0:
            print(f"   ✅ THIS FRAME CONTAINS TARGET VALUES!")
        else:
            print(f"   ❌ No target values found in this frame")
            
        return results
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return {'error': str(e)}

def interactive_frame_tester():
    """Interactive tool to test frames"""
    
    print("🚀 INTERACTIVE ISKRA AM550 FRAME TESTER")
    print("=" * 60)
    print("This tool helps you find frames containing your target values:")
    print("   Target 1: 16384 (OBIS 1.8.0 - Active Energy)")
    print("   Target 2: 0.12 (OBIS 1.7.0 - Active Power)")
    print("\nPaste frame hex data (without spaces) or 'quit' to exit")
    print("Example: 96aa955737ab678a79a2...")
    
    frame_count = 1
    successful_frames = []
    
    while True:
        try:
            print(f"\n--- Frame {frame_count} ---")
            user_input = input("Enter frame hex (or 'quit'): ").strip()
            
            if user_input.lower() in ['quit', 'exit', 'q']:
                break
                
            if not user_input:
                continue
                
            # Clean the input
            frame_hex = user_input.replace(' ', '').replace('\n', '').replace('\t', '')
            
            if len(frame_hex) < 20:
                print("❌ Frame too short (minimum 10 bytes)")
                continue
                
            if not all(c in '0123456789abcdefABCDEF' for c in frame_hex):
                print("❌ Invalid hex characters")
                continue
            
            # Analyze the frame
            result = quick_analysis(frame_hex, f"Frame {frame_count}")
            
            if 'error' not in result:
                total_matches = len(result.get('target_16384_matches', [])) + len(result.get('target_012_matches', []))
                
                if total_matches > 0:
                    successful_frames.append({
                        'frame_number': frame_count,
                        'frame_hex': frame_hex,
                        'result': result
                    })
                    print(f"   🎉 ADDED TO SUCCESSFUL FRAMES LIST!")
            
            frame_count += 1
            
        except KeyboardInterrupt:
            print("\n\n👋 Interrupted by user")
            break
        except Exception as e:
            print(f"❌ Error processing input: {e}")
    
    # Summary
    print(f"\n🎯 TESTING SESSION SUMMARY")
    print(f"=" * 40)
    print(f"Total frames tested: {frame_count - 1}")
    print(f"Frames with target values: {len(successful_frames)}")
    
    if successful_frames:
        print(f"\n✅ SUCCESSFUL FRAMES:")
        for frame_info in successful_frames:
            print(f"   Frame {frame_info['frame_number']}:")
            print(f"      16384 matches: {len(frame_info['result']['target_16384_matches'])}")
            print(f"      0.12 matches: {len(frame_info['result']['target_012_matches'])}")
            print(f"      Hex: {frame_info['frame_hex'][:50]}...")
        
        # Generate test code
        print(f"\n📝 PYTHON TEST CODE:")
        print("# Add these frames to your test cases:")
        print("successful_frames = [")
        for frame_info in successful_frames:
            print(f'    "{frame_info["frame_hex"]}",  # Frame {frame_info["frame_number"]} - has target values')
        print("]")
    else:
        print(f"\n❌ No frames contained the target values (16384, 0.12)")
        print(f"You may need to:")
        print(f"   1. Capture frames during specific OBIS requests")
        print(f"   2. Try frames from different time periods") 
        print(f"   3. Check if values are encoded differently")

if __name__ == "__main__":
    # Test the existing frames first
    print("🔍 TESTING EXISTING FRAMES FIRST:")
    
    existing_frames = [
        ("Existing Frame 1", "96aa955737ab678a79a25a61dbd5b3ea67d2242b8627d2959b653af05440b345e3386cc5b04e5451a011b72038cf4492f5d304a2cd92caa58c932e2c"),
        ("Existing Frame 2", "96b220abe2e6f470b09c8a18a46d3da74ee745dfbbd24b845455132aba6133ca9328cc833ab7964b65b35ece721e882dc42d9cec3537d04cf9a15b"),
        ("Existing Frame 3", "96bae64d625626667b0cb676fbdacb45713f62236aa8f43966d6b62166b88da5925429f225e75bf26b330f0a71a0d4a34c6d3a214491236c1a79ab")
    ]
    
    for frame_name, frame_hex in existing_frames:
        quick_analysis(frame_hex, frame_name)
    
    print(f"\n" + "="*60)
    
    # Ask if user wants to test more frames
    response = input("\nWould you like to test additional frames interactively? (y/n): ").strip().lower()
    
    if response in ['y', 'yes']:
        interactive_frame_tester()
    else:
        print("👋 Analysis complete!")