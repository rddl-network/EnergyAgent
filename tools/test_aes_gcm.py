#!/usr/bin/env python3
"""
Test AES-GCM decryption instead of AES-CTR using the correct frame structure
"""

import binascii
from Crypto.Cipher import AES
import struct
from datetime import datetime

def test_aes_gcm_decryption():
    """Test AES-GCM decryption with various approaches"""
    encryption_key = '5913F89BDEDBF557D3A2C85442856C98'
    
    with open('../optimized_frames.log', 'r') as f:
        all_frames = [line.strip() for line in f if line.strip()]
    
    print("🔐 TESTING AES-GCM DECRYPTION")
    print("=" * 35)
    
    frame_hex = all_frames[0]
    frame_bytes = bytes.fromhex(frame_hex.replace(' ', ''))
    key = bytes.fromhex(encryption_key)
    
    print(f"Frame length: {len(frame_bytes)} bytes")
    print(f"Using our correct structure understanding...")
    print()
    
    # Information field is bytes 16 to N-3
    info_start = 16
    info_end = len(frame_bytes) - 3
    information_field = frame_bytes[info_start:info_end]
    
    print(f"Information field: bytes {info_start}-{info_end-1} ({len(information_field)} bytes)")
    
    # Frame counter at bytes 20-21 (within information field)
    frame_counter = frame_bytes[20:22]
    frame_counter_value = struct.unpack('>H', frame_counter)[0]
    
    print(f"Frame counter: {frame_counter_value} (0x{frame_counter.hex()})")
    
    # Different GCM approaches
    approaches = [
        {
            'name': 'GCM with CTR-style nonce',
            'ciphertext_start': 22,
            'nonce_method': 'ctr_style',
            'auth_data': None
        },
        {
            'name': 'GCM with simple counter nonce',
            'ciphertext_start': 22,
            'nonce_method': 'simple_counter',
            'auth_data': None
        },
        {
            'name': 'GCM with HDLC header as auth data',
            'ciphertext_start': 22,
            'nonce_method': 'ctr_style',
            'auth_data': frame_bytes[:16]  # HDLC header as AAD
        },
        {
            'name': 'GCM with info field header as auth data',
            'ciphertext_start': 22,
            'nonce_method': 'ctr_style',
            'auth_data': frame_bytes[16:22]  # Info field header as AAD
        },
        {
            'name': 'GCM decrypt entire info field',
            'ciphertext_start': 16,
            'nonce_method': 'ctr_style',
            'auth_data': frame_bytes[:16]  # HDLC header as AAD
        },
        {
            'name': 'GCM with system title as nonce',
            'ciphertext_start': 22,
            'nonce_method': 'system_title',
            'auth_data': None
        }
    ]
    
    system_title = b"ISKRAAM5"
    
    for i, approach in enumerate(approaches):
        print(f"\n🧪 APPROACH {i+1}: {approach['name']}")
        print("-" * (len(approach['name']) + 15))
        
        try:
            # Determine ciphertext
            if approach['ciphertext_start'] == 22:
                ciphertext = frame_bytes[22:info_end]
            else:
                ciphertext = information_field
            
            print(f"   Ciphertext: {len(ciphertext)} bytes from position {approach['ciphertext_start']}")
            
            # Construct nonce based on method
            if approach['nonce_method'] == 'ctr_style':
                # Same as CTR method
                nonce = system_title + frame_counter + b'\x00\x00' + bytes([0x30]) + b'\x00\x00\x02'
            elif approach['nonce_method'] == 'simple_counter':
                # Just system title + counter
                nonce = system_title + frame_counter
            elif approach['nonce_method'] == 'system_title':
                # System title + some padding
                nonce = system_title + b'\x00\x00\x00\x00'
            
            print(f"   Nonce ({len(nonce)} bytes): {nonce.hex()}")
            
            # Handle auth data
            auth_data = approach['auth_data']
            if auth_data:
                print(f"   Auth data ({len(auth_data)} bytes): {auth_data.hex()}")
            else:
                print(f"   Auth data: None")
            
            # GCM needs different nonce lengths (typically 12 bytes)
            if len(nonce) > 12:
                nonce_gcm = nonce[:12]  # Truncate to 12 bytes
                print(f"   GCM nonce (12 bytes): {nonce_gcm.hex()}")
            else:
                nonce_gcm = nonce + b'\x00' * (12 - len(nonce))  # Pad to 12 bytes
                print(f"   GCM nonce (padded): {nonce_gcm.hex()}")
            
            # Try GCM decryption
            cipher = AES.new(key, AES.MODE_GCM, nonce=nonce_gcm)
            
            if auth_data:
                cipher.update(auth_data)
            
            # For GCM, we need to handle the authentication tag
            # Try different tag lengths and positions
            tag_lengths = [16, 12, 8]  # Common GCM tag lengths
            
            decryption_success = False
            
            for tag_len in tag_lengths:
                if len(ciphertext) <= tag_len:
                    continue
                    
                try:
                    # Tag could be at the end
                    actual_ciphertext = ciphertext[:-tag_len]
                    tag = ciphertext[-tag_len:]
                    
                    # Reset cipher for each attempt
                    cipher = AES.new(key, AES.MODE_GCM, nonce=nonce_gcm)
                    if auth_data:
                        cipher.update(auth_data)
                    
                    decrypted = cipher.decrypt_and_verify(actual_ciphertext, tag)
                    
                    print(f"   ✅ SUCCESS with {tag_len}-byte tag!")
                    print(f"   Tag: {tag.hex()}")
                    print(f"   Decrypted: {len(decrypted)} bytes")
                    print(f"   First 32 bytes: {decrypted[:32].hex()}")
                    
                    # Look for energy values
                    energy_count = 0
                    for j in range(len(decrypted) - 1):
                        try:
                            val16 = struct.unpack('>H', decrypted[j:j+2])[0]
                            if 15000 <= val16 <= 18000:
                                energy_count += 1
                        except:
                            pass
                    
                    print(f"   Energy values found: {energy_count}")
                    decryption_success = True
                    break
                    
                except Exception as e:
                    # Try tag at the beginning
                    try:
                        tag = ciphertext[:tag_len]
                        actual_ciphertext = ciphertext[tag_len:]
                        
                        cipher = AES.new(key, AES.MODE_GCM, nonce=nonce_gcm)
                        if auth_data:
                            cipher.update(auth_data)
                        
                        decrypted = cipher.decrypt_and_verify(actual_ciphertext, tag)
                        
                        print(f"   ✅ SUCCESS with {tag_len}-byte tag at start!")
                        print(f"   Tag: {tag.hex()}")
                        print(f"   Decrypted: {len(decrypted)} bytes")
                        print(f"   First 32 bytes: {decrypted[:32].hex()}")
                        decryption_success = True
                        break
                        
                    except Exception as e2:
                        continue
            
            if not decryption_success:
                print(f"   ❌ Failed with all tag lengths")
                
        except Exception as e:
            print(f"   ❌ Failed: {e}")

def test_gcm_with_different_structures():
    """Test GCM with different interpretations of the frame structure"""
    print(f"\n🔍 TESTING GCM WITH DIFFERENT STRUCTURE INTERPRETATIONS")
    print("=" * 58)
    
    encryption_key = '5913F89BDEDBF557D3A2C85442856C98'
    key = bytes.fromhex(encryption_key)
    
    with open('../optimized_frames.log', 'r') as f:
        all_frames = [line.strip() for line in f if line.strip()]
    
    frame_hex = all_frames[0]
    frame_bytes = bytes.fromhex(frame_hex.replace(' ', ''))
    
    # Test scenarios based on DLMS/COSEM specifications
    scenarios = [
        {
            'name': 'DLMS Security Suite 0 (AES-GCM-128)',
            'nonce': frame_bytes[9:16] + frame_bytes[20:22] + b'\x00\x00\x00\x01',  # System title + counter + invocation
            'aad': frame_bytes[16:22],  # DLMS header
            'ciphertext': frame_bytes[22:-3],  # Payload without FCS/end
            'tag_pos': 'end'
        },
        {
            'name': 'DLMS Security Suite 1 (AES-GCM-128)',
            'nonce': b'ISKRAAM5' + frame_bytes[20:22] + b'\x00\x01',  # Shorter nonce
            'aad': frame_bytes[:22],  # Entire header
            'ciphertext': frame_bytes[22:-3],
            'tag_pos': 'end'
        },
        {
            'name': 'Custom GCM with HDLC separation',
            'nonce': b'ISKRAAM5' + frame_bytes[20:22] + b'\x30\x00',  # Our CTR-style nonce shortened
            'aad': frame_bytes[:16],  # HDLC header only
            'ciphertext': frame_bytes[22:-3],
            'tag_pos': 'separate'
        }
    ]
    
    for scenario in scenarios:
        print(f"\n📋 SCENARIO: {scenario['name']}")
        print("-" * (len(scenario['name']) + 12))
        
        try:
            nonce = scenario['nonce'][:12]  # GCM nonce must be 12 bytes
            aad = scenario['aad']
            ciphertext = scenario['ciphertext']
            
            print(f"   Nonce: {nonce.hex()}")
            print(f"   AAD: {aad.hex()}")
            print(f"   Ciphertext: {len(ciphertext)} bytes")
            
            # Try different tag handling
            for tag_len in [16, 12, 8]:
                try:
                    if scenario['tag_pos'] == 'end' and len(ciphertext) > tag_len:
                        actual_ciphertext = ciphertext[:-tag_len]
                        tag = ciphertext[-tag_len:]
                    elif scenario['tag_pos'] == 'separate':
                        # Tag might be in FCS or separate
                        actual_ciphertext = ciphertext
                        tag = frame_bytes[-3-tag_len:-3]  # Before FCS
                    else:
                        continue
                    
                    cipher = AES.new(key, AES.MODE_GCM, nonce=nonce)
                    cipher.update(aad)
                    
                    decrypted = cipher.decrypt_and_verify(actual_ciphertext, tag)
                    
                    print(f"   ✅ SUCCESS with {tag_len}-byte tag!")
                    print(f"   Decrypted: {len(decrypted)} bytes")
                    print(f"   Sample: {decrypted[:20].hex()}")
                    break
                    
                except Exception as e:
                    continue
            else:
                print(f"   ❌ No valid decryption found")
                
        except Exception as e:
            print(f"   ❌ Setup failed: {e}")

def compare_ctr_vs_gcm():
    """Compare our working CTR method with GCM attempts"""
    print(f"\n⚖️  COMPARING CTR (WORKING) VS GCM (TESTING)")
    print("=" * 47)
    
    encryption_key = '5913F89BDEDBF557D3A2C85442856C98'
    key = bytes.fromhex(encryption_key)
    
    with open('../optimized_frames.log', 'r') as f:
        all_frames = [line.strip() for line in f if line.strip()]
    
    frame_hex = all_frames[0]
    frame_bytes = bytes.fromhex(frame_hex.replace(' ', ''))
    
    # Our working CTR method
    print("🔄 CTR METHOD (Known Working):")
    try:
        from Crypto.Util import Counter
        
        frame_counter = frame_bytes[20:22]
        ciphertext = frame_bytes[22:-3]
        system_title = b"ISKRAAM5"
        nonce = system_title + frame_counter + b'\x00\x00' + bytes([0x30]) + b'\x00\x00\x02'
        
        ctr = Counter.new(128, initial_value=1)
        cipher = AES.new(key, AES.MODE_CTR, counter=ctr)
        decrypted_ctr = cipher.decrypt(ciphertext)
        
        print(f"   ✅ CTR Success: {len(decrypted_ctr)} bytes")
        print(f"   Sample: {decrypted_ctr[:20].hex()}")
        
        # Count energy values
        energy_count = 0
        for i in range(len(decrypted_ctr) - 1):
            try:
                val16 = struct.unpack('>H', decrypted_ctr[i:i+2])[0]
                if 15000 <= val16 <= 18000:
                    energy_count += 1
            except:
                pass
        print(f"   Energy values: {energy_count}")
        
    except Exception as e:
        print(f"   ❌ CTR failed: {e}")
    
    print(f"\n💭 ANALYSIS:")
    print("   If GCM doesn't work but CTR does, it suggests:")
    print("   1. The meter uses CTR mode, not GCM")
    print("   2. Or GCM is used but with different parameters")
    print("   3. The frame structure might have CTR-specific elements")

def main():
    test_aes_gcm_decryption()
    test_gcm_with_different_structures()
    compare_ctr_vs_gcm()

if __name__ == "__main__":
    main()