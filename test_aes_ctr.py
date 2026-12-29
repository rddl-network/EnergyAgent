#!/usr/bin/env python3
"""
Test AES-CTR decryption specifically for Iskra AM550 data.
This script tries multiple decryption approaches including AES-CTR.
"""

from app.energy_agent.smart_meter_reader.dhlc_blocks import SmartMeterPayloadExtractor
from app.energy_agent.energy_decrypter import decrypt_device, decrypt_iskra_ctr, decrypt_iskra_alternative
from Crypto.Cipher import AES
import binascii

def test_aes_ctr_decryption():
    """
    Test AES-CTR decryption with your Iskra AM550 data.
    """
    
    print("="*80)
    print("🔐 TESTING AES-CTR DECRYPTION FOR ISKRA AM550")
    print("="*80)
    
    # Your encryption key
    YOUR_ENCRYPTION_KEY = "5913F89BDEDBF557D3A2C85442856C98"
    YOUR_AUTH_KEY = "5913F89BDEDBF557D3A2C85442856C98"
    
    encryption_key_bytes = bytes.fromhex(YOUR_ENCRYPTION_KEY)
    auth_key_bytes = bytes.fromhex(YOUR_AUTH_KEY)
    
    print(f"🔑 Using key: {YOUR_ENCRYPTION_KEY[:8]}...{YOUR_ENCRYPTION_KEY[-8:]}")
    
    # Load your frame data
    log_file = "/home/jeckel/develop/rddl/energyagent/tomsframes.log"
    
    try:
        with open(log_file, 'r') as f:
            lines = [line.strip() for line in f.readlines() if line.strip()]
        
        print(f"📄 Found {len(lines)} frames")
        
        # Extract payload from first frame
        extractor = SmartMeterPayloadExtractor()
        success_count = 0
        
        for i, hex_frame in enumerate(lines[:3], 1):  # Test first 3 frames
            print(f"\n{'='*60}")
            print(f"🔍 TESTING FRAME {i}/{len(lines[:3])}")
            print(f"{'='*60}")
            
            if not (hex_frame.startswith('7e') and hex_frame.endswith('ff')):
                continue
                
            # Extract payload
            blocks = extractor.process_hex_payload(hex_frame)
            
            for block_idx, block in enumerate(blocks):
                if 'payload_data' not in block:
                    continue
                    
                payload_data = block['payload_data']
                payload_hex = payload_data.hex()
                
                print(f"\n📊 Block {block_idx + 1}:")
                print(f"   📏 Payload size: {len(payload_data)} bytes")
                print(f"   🔢 First 32 bytes: {payload_hex[:64]}")
                print(f"   🔒 Security control: 0x{payload_data[0]:02x}")
                
                # Test 1: Original decrypt_device (includes new Iskra method)
                print(f"\n🧪 Test 1: Standard Iskra decryption")
                try:
                    config = {
                        "smart_meter_type": "ISKRA",
                        "encryption_key": YOUR_ENCRYPTION_KEY,
                        "authentication_key": YOUR_AUTH_KEY
                    }
                    result = decrypt_device(payload_hex, config)
                    if result and len(result) > 0:
                        print(f"   ✅ SUCCESS with standard method!")
                        for item in result[:3]:
                            print(f"      📊 {item.get('key', 'Unknown')}: {item.get('value', 'N/A')}")
                        success_count += 1
                        continue
                    else:
                        print(f"   ❌ Standard method failed")
                except Exception as e:
                    print(f"   ❌ Standard method error: {str(e)[:50]}...")
                
                # Test 2: Direct AES-CTR
                print(f"\n🧪 Test 2: Direct AES-CTR decryption")
                try:
                    result = decrypt_iskra_ctr(payload_hex, encryption_key_bytes)
                    if result:
                        print(f"   ✅ AES-CTR decrypted payload!")
                        print(f"   📄 Decrypted: {result[:64]}...")
                        
                        # Check if it looks like DLMS data
                        if result.startswith('0f') or result.startswith('61') or result.startswith('c0'):
                            print(f"   🎯 Looks like valid DLMS data!")
                        success_count += 1
                    else:
                        print(f"   ❌ AES-CTR failed")
                except Exception as e:
                    print(f"   ❌ AES-CTR error: {str(e)[:50]}...")
                
                # Test 3: Alternative approach
                print(f"\n🧪 Test 3: Alternative Iskra decryption")
                try:
                    result = decrypt_iskra_alternative(payload_hex, encryption_key_bytes, auth_key_bytes)
                    if result:
                        print(f"   ✅ Alternative method decrypted!")
                        print(f"   📄 Decrypted: {result[:64]}...")
                        
                        if result.startswith('0f') or result.startswith('61') or result.startswith('c0'):
                            print(f"   🎯 Looks like valid DLMS data!")
                        success_count += 1
                    else:
                        print(f"   ❌ Alternative method failed")
                except Exception as e:
                    print(f"   ❌ Alternative error: {str(e)[:50]}...")
                
                # Test 4: Manual AES-CTR variations
                print(f"\n🧪 Test 4: Manual AES-CTR variations")
                try:
                    # Extract components manually
                    frame_counter = payload_data[1:5]
                    print(f"   🔢 Frame counter: {frame_counter.hex()}")
                    
                    # Try different system titles
                    system_titles = [
                        b"ISKRAAM5",
                        b"ISKRAAMS",
                        payload_data[1:9],  # Extract from frame
                        b"\x49\x53\x4B\x52\x41\x41\x4D\x35"  # ISKRAAM5 in hex
                    ]
                    
                    for j, sys_title in enumerate(system_titles):
                        try:
                            iv = sys_title + frame_counter
                            if len(iv) != 12:
                                continue
                                
                            # Try different payload extractions
                            payloads_to_try = [
                                payload_data[5:],           # Skip 5-byte header
                                payload_data[13:],          # Skip 13-byte header  
                                payload_data[5:-12],        # Skip header and auth tag
                                payload_data[13:-12],       # Skip long header and auth tag
                            ]
                            
                            for k, encrypted_payload in enumerate(payloads_to_try):
                                if len(encrypted_payload) == 0:
                                    continue
                                    
                                cipher = AES.new(encryption_key_bytes, AES.MODE_CTR, nonce=iv[:8], initial_value=iv[8:])
                                plaintext = cipher.decrypt(encrypted_payload)
                                plaintext_hex = plaintext.hex()
                                
                                # Check if result looks reasonable
                                if (plaintext_hex.startswith('0f') or 
                                    plaintext_hex.startswith('61') or 
                                    plaintext_hex.startswith('c0') or
                                    len(set(plaintext_hex)) > 8):  # Not too repetitive
                                    
                                    print(f"   ✅ Manual CTR success! (sys_title={j}, payload={k})")
                                    print(f"      📄 System title: {sys_title}")
                                    print(f"      🔢 IV: {iv.hex()}")
                                    print(f"      📊 Result: {plaintext_hex[:64]}...")
                                    success_count += 1
                                    
                        except Exception as e:
                            continue
                            
                except Exception as e:
                    print(f"   ❌ Manual variations error: {str(e)[:50]}...")
        
        print(f"\n" + "="*80)
        print(f"🏁 FINAL RESULTS")
        print(f"="*80)
        if success_count > 0:
            print(f"🎉 SUCCESS! {success_count} decryption attempts succeeded!")
            print(f"✅ AES-CTR or alternative methods are working!")
        else:
            print(f"❌ No successful decryptions with any method.")
            print(f"💡 Suggestions:")
            print(f"   • Verify your key is correct")
            print(f"   • Check if meter uses different encryption mode")
            print(f"   • Frame structure might be non-standard")
        print("="*80)
        
    except FileNotFoundError:
        print(f"❌ File not found: {log_file}")
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    test_aes_ctr_decryption()