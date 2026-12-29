#!/usr/bin/env python3
"""
Direct AES-CTR test on raw Iskra AM550 payload data.
This bypasses the complex extraction and tests decryption directly.
"""

from Crypto.Cipher import AES
import binascii

def test_direct_aes_ctr():
    """
    Test AES-CTR directly on extracted payload data.
    """
    
    print("="*80)
    print("🔐 DIRECT AES-CTR TEST ON ISKRA AM550 PAYLOAD")
    print("="*80)
    
    # Your encryption key
    YOUR_ENCRYPTION_KEY = "5913F89BDEDBF557D3A2C85442856C98"
    encryption_key_bytes = bytes.fromhex(YOUR_ENCRYPTION_KEY)
    
    print(f"🔑 Using key: {YOUR_ENCRYPTION_KEY}")
    
    # Sample payloads from your frames (extracted from the logs above)
    test_payloads = [
        "96aa955737ab678a79a25a61dbd5b3ea67d2242b8627d2959b653af05440b345e3386cc5b04e5451a011b72038cf4492f5d304a2cd92caa58c932e2c",
        "96b220abe2e6f470b09c8a18a46d3da74ee745dfbbd24b845455132aba6133ca9328cc833ab7964b65b35ece721e882dc42d9cec3537d04cf9a15b",
        "96bae64d625626667b0cb676fbdacb45713f62236aa8f43966d6b62166b88da5925429f225e75bf26b330f0a71a0d4a34c6d3a214491236c1a79ab"
    ]
    
    for i, payload_hex in enumerate(test_payloads, 1):
        print(f"\n{'='*60}")
        print(f"🧪 TESTING PAYLOAD {i}")
        print(f"{'='*60}")
        
        payload_data = bytes.fromhex(payload_hex)
        print(f"📏 Payload size: {len(payload_data)} bytes")
        print(f"🔒 Security control: 0x{payload_data[0]:02x}")
        
        # Extract frame counter
        frame_counter = payload_data[1:5]
        print(f"🔢 Frame counter: {frame_counter.hex()} ({int.from_bytes(frame_counter, 'big')})")
        
        # Test various AES-CTR configurations
        test_configs = [
            {
                "name": "Standard Iskra (ISKRAAM5 + FC)",
                "system_title": b"ISKRAAM5",
                "frame_counter": frame_counter,
                "payload_start": 5,
                "payload_end": None
            },
            {
                "name": "Iskra with auth tag removal",
                "system_title": b"ISKRAAM5", 
                "frame_counter": frame_counter,
                "payload_start": 5,
                "payload_end": -12
            },
            {
                "name": "Alternative system title",
                "system_title": b"ISKRAAMS",
                "frame_counter": frame_counter, 
                "payload_start": 5,
                "payload_end": -12
            },
            {
                "name": "Extracted system title",
                "system_title": payload_data[1:9],  # Extract from frame
                "frame_counter": payload_data[9:13],
                "payload_start": 13,
                "payload_end": -12
            },
            {
                "name": "Short header",
                "system_title": b"ISKR",
                "frame_counter": frame_counter[:4],
                "payload_start": 5,
                "payload_end": None
            }
        ]
        
        success_found = False
        
        for config in test_configs:
            try:
                print(f"\n🔧 Testing: {config['name']}")
                
                system_title = config["system_title"]
                fc = config["frame_counter"]
                
                # Create IV (nonce + counter)
                if len(system_title) + len(fc) == 12:
                    iv = system_title + fc
                elif len(system_title) + len(fc) < 12:
                    # Pad to 12 bytes
                    iv = (system_title + fc).ljust(12, b'\x00')
                else:
                    # Truncate to 12 bytes
                    iv = (system_title + fc)[:12]
                
                print(f"   📍 System title: {system_title} ({len(system_title)} bytes)")
                print(f"   🔢 Frame counter: {fc.hex()} ({len(fc)} bytes)")
                print(f"   🎯 IV: {iv.hex()} ({len(iv)} bytes)")
                
                # Extract encrypted payload
                start = config["payload_start"]
                end = config["payload_end"]
                
                if end is None:
                    encrypted_payload = payload_data[start:]
                else:
                    encrypted_payload = payload_data[start:end]
                
                if len(encrypted_payload) == 0:
                    print(f"   ⚠️  Empty payload, skipping")
                    continue
                
                print(f"   📦 Encrypted payload: {len(encrypted_payload)} bytes")
                
                # Try different CTR configurations
                ctr_configs = [
                    {"nonce": iv[:8], "initial_value": iv[8:4]},  # Standard 8+4
                    {"nonce": iv[:12], "initial_value": 0},       # 12-byte nonce
                    {"nonce": iv[:16] if len(iv) >= 16 else iv.ljust(16, b'\x00'), "initial_value": 0},  # 16-byte nonce
                ]
                
                for j, ctr_config in enumerate(ctr_configs):
                    try:
                        if len(ctr_config["nonce"]) > 16:
                            continue
                            
                        if isinstance(ctr_config["initial_value"], int):
                            cipher = AES.new(encryption_key_bytes, AES.MODE_CTR, nonce=ctr_config["nonce"])
                        else:
                            if len(ctr_config["initial_value"]) > 0:
                                cipher = AES.new(encryption_key_bytes, AES.MODE_CTR, 
                                               nonce=ctr_config["nonce"], 
                                               initial_value=ctr_config["initial_value"])
                            else:
                                cipher = AES.new(encryption_key_bytes, AES.MODE_CTR, nonce=ctr_config["nonce"])
                        
                        plaintext = cipher.decrypt(encrypted_payload)
                        plaintext_hex = plaintext.hex()
                        
                        # Check if result looks like DLMS data
                        looks_valid = (
                            plaintext_hex.startswith(('0f', '61', 'c0', '01', '02', '03')) or
                            len(set(plaintext_hex)) > 8 or  # Not too repetitive
                            any(ord(b) < 128 and ord(b) > 31 for b in plaintext if isinstance(b, int)) or  # Has printable chars
                            b'\x0f' in plaintext or b'\x61' in plaintext  # DLMS markers
                        )
                        
                        print(f"      🔧 CTR config {j+1}: nonce={len(ctr_config['nonce'])} bytes")
                        print(f"      📄 Result: {plaintext_hex[:32]}...")
                        
                        if looks_valid:
                            print(f"      ✅ POTENTIAL SUCCESS! Result looks valid!")
                            print(f"      📊 Full result: {plaintext_hex}")
                            print(f"      🔤 ASCII: {plaintext[:50]}")
                            success_found = True
                        else:
                            print(f"      ❌ Result doesn't look like DLMS data")
                            
                    except Exception as e:
                        print(f"      ❌ CTR config {j+1} failed: {str(e)[:30]}...")
                
            except Exception as e:
                print(f"   ❌ Config failed: {str(e)[:50]}...")
        
        if not success_found:
            print(f"\n❌ No valid decryptions found for payload {i}")
        else:
            print(f"\n✅ Found potential valid decryption for payload {i}!")
    
    print(f"\n" + "="*80)
    print(f"🏁 DIRECT AES-CTR TEST COMPLETE")
    print(f"="*80)

if __name__ == "__main__":
    test_direct_aes_ctr()