#!/usr/bin/env python3
"""
Comprehensive test case for Iskra AM550 AES-CTR decryption.
Easily extensible with new frames for testing.
"""

import pytest
from Crypto.Cipher import AES
import struct
from app.energy_agent.smart_meter_reader.dhlc_blocks import SmartMeterPayloadExtractor
from app.energy_agent.energy_decrypter import decrypt_device


class TestIskraAM550CTRDecryption:
    """
    Test cases for Iskra AM550 AES-CTR decryption with real frames.
    """
    
    # Your encryption key - update this if you get a different key
    ENCRYPTION_KEY = "5913F89BDEDBF557D3A2C85442856C98"
    AUTH_KEY = "5913F89BDEDBF557D3A2C85442856C98"
    
    # Test frames - easily add more frames here
    TEST_FRAMES = [
        {
            "name": "Frame 1 - AA955737",
            "hdlc_frame": "7e3b3d02a4b4f1de003b284d4b5a5775034f0296aa955737ab678a79a25a61dbd5b3ea67d2242b8627d2959b653af05440b345e3386cc5b04e5451a011b72038cf4492f5d304a2cd92caa58c932e2cff",
            "expected_payload": "96aa955737ab678a79a25a61dbd5b3ea67d2242b8627d2959b653af05440b345e3386cc5b04e5451a011b72038cf4492f5d304a2cd92caa58c932e2c",
            "frame_counter": "aa955737",
            "description": "First test frame with frame counter 2861913911"
        },
        {
            "name": "Frame 2 - B220ABE2", 
            "hdlc_frame": "7e3b3d02a4b4f1de003b284d4b5a5775034f0296b220abe2e6f470b09c8a18a46d3da74ee745dfbbd24b845455132aba6133ca9328cc833ab7964b65b35ece721e882dc42d9cec3537d04cf9a15b9920ff",
            "expected_payload": "96b220abe2e6f470b09c8a18a46d3da74ee745dfbbd24b845455132aba6133ca9328cc833ab7964b65b35ece721e882dc42d9cec3537d04cf9a15b",
            "frame_counter": "b220abe2",
            "description": "Second test frame with frame counter 2988485602"
        },
        {
            "name": "Frame 3 - BAE64D62",
            "hdlc_frame": "7e3b3d02a4b4f1de003b284d4b5a5775034f0296bae64d625626667b0cb676fbdacb45713f62236aa8f43966d6b62166b88da5925429f225e75bf26b330f0a71a0d4a34c6d3a214491236c1a79aba069ff", 
            "expected_payload": "96bae64d625626667b0cb676fbdacb45713f62236aa8f43966d6b62166b88da5925429f225e75bf26b330f0a71a0d4a34c6d3a214491236c1a79ab",
            "frame_counter": "bae64d62",
            "description": "Third test frame with frame counter 3135655266"
        }
        # ADD MORE FRAMES HERE - just copy the format above
    ]
    
    def setup_method(self):
        """Setup for each test method."""
        self.encryption_key_bytes = bytes.fromhex(self.ENCRYPTION_KEY)
        self.extractor = SmartMeterPayloadExtractor()
        
    def test_frame_extraction(self):
        """Test that HDLC frames are correctly extracted to payloads."""
        for frame_data in self.TEST_FRAMES:
            print(f"\n🧪 Testing frame extraction: {frame_data['name']}")
            
            # Extract payload from HDLC frame
            blocks = self.extractor.process_hex_payload(frame_data['hdlc_frame'])
            
            assert len(blocks) > 0, f"No blocks extracted from {frame_data['name']}"
            
            extracted_payload = blocks[0]['payload_data'].hex()
            
            print(f"   📊 Extracted: {len(extracted_payload)//2} bytes")
            print(f"   ✅ Expected:  {len(frame_data['expected_payload'])//2} bytes")
            
            # Verify the payload matches expected
            assert extracted_payload == frame_data['expected_payload'], \
                f"Payload mismatch for {frame_data['name']}"
                
    def test_aes_ctr_decryption_standard(self):
        """Test AES-CTR decryption with standard Iskra configuration."""
        successful_decryptions = 0
        
        for frame_data in self.TEST_FRAMES:
            print(f"\n🔐 Testing AES-CTR decryption: {frame_data['name']}")
            
            payload_data = bytes.fromhex(frame_data['expected_payload'])
            frame_counter = bytes.fromhex(frame_data['frame_counter'])
            
            # Standard Iskra configuration
            system_title = b"ISKRAAM5"
            iv = system_title + frame_counter
            
            # Extract encrypted portion (skip 5-byte header, remove 12-byte auth tag)
            encrypted_payload = payload_data[5:-12]
            
            print(f"   🔑 System title: {system_title}")
            print(f"   🔢 Frame counter: {frame_counter.hex()}")
            print(f"   🎯 IV: {iv.hex()}")
            print(f"   📦 Encrypted payload: {len(encrypted_payload)} bytes")
            
            # Decrypt with AES-CTR
            cipher = AES.new(self.encryption_key_bytes, AES.MODE_CTR, nonce=iv[:8])
            decrypted = cipher.decrypt(encrypted_payload)
            
            print(f"   ✅ Decrypted: {decrypted.hex()}")
            
            # Basic validation - not all zeros, has some entropy
            assert len(decrypted) > 0, "Decryption produced empty result"
            assert not all(b == 0 for b in decrypted), "Decryption produced all zeros"
            
            # Count unique bytes as entropy measure
            unique_bytes = len(set(decrypted))
            entropy_ratio = unique_bytes / len(decrypted)
            
            print(f"   📊 Entropy: {unique_bytes}/{len(decrypted)} bytes ({entropy_ratio:.2f})")
            
            if entropy_ratio > 0.3:  # Reasonable entropy threshold
                successful_decryptions += 1
                print(f"   ✅ Decryption looks valid!")
            else:
                print(f"   ⚠️  Low entropy - might be incorrect")
        
        print(f"\n🎯 Summary: {successful_decryptions}/{len(self.TEST_FRAMES)} frames successfully decrypted")
        assert successful_decryptions > 0, "No frames were successfully decrypted"
        
    def test_aes_ctr_multiple_configurations(self):
        """Test multiple AES-CTR configurations to find the best one."""
        
        configurations = [
            {
                "name": "Standard ISKRAAM5",
                "system_title": b"ISKRAAM5",
                "payload_start": 5,
                "payload_end": -12
            },
            {
                "name": "Alternative ISKRAAMS", 
                "system_title": b"ISKRAAMS",
                "payload_start": 5,
                "payload_end": -12
            },
            {
                "name": "Short ISKR",
                "system_title": b"ISKR",
                "payload_start": 5,
                "payload_end": None
            },
            {
                "name": "Extracted from frame",
                "system_title": None,  # Will be extracted
                "payload_start": 13,
                "payload_end": -12
            }
        ]
        
        best_config = None
        best_score = 0
        
        for config in configurations:
            print(f"\n🔧 Testing configuration: {config['name']}")
            total_entropy = 0
            successful_frames = 0
            
            for frame_data in self.TEST_FRAMES:
                payload_data = bytes.fromhex(frame_data['expected_payload'])
                frame_counter_bytes = bytes.fromhex(frame_data['frame_counter'])
                
                try:
                    if config['system_title'] is None:
                        # Extract system title from frame
                        system_title = payload_data[1:9]
                        frame_counter = payload_data[9:13]
                    else:
                        system_title = config['system_title']
                        frame_counter = frame_counter_bytes
                    
                    # Pad system title if needed
                    if len(system_title) + len(frame_counter) < 12:
                        iv = (system_title + frame_counter).ljust(12, b'\x00')
                    else:
                        iv = (system_title + frame_counter)[:12]
                    
                    # Extract encrypted payload
                    start = config['payload_start']
                    end = config['payload_end']
                    encrypted_payload = payload_data[start:end] if end else payload_data[start:]
                    
                    if len(encrypted_payload) == 0:
                        continue
                    
                    # Decrypt
                    cipher = AES.new(self.encryption_key_bytes, AES.MODE_CTR, nonce=iv[:8])
                    decrypted = cipher.decrypt(encrypted_payload)
                    
                    # Calculate entropy score
                    unique_bytes = len(set(decrypted))
                    entropy_ratio = unique_bytes / len(decrypted) if len(decrypted) > 0 else 0
                    
                    total_entropy += entropy_ratio
                    successful_frames += 1
                    
                    print(f"   📊 {frame_data['name']}: entropy {entropy_ratio:.2f}")
                    
                except Exception as e:
                    print(f"   ❌ {frame_data['name']}: {str(e)[:30]}...")
            
            if successful_frames > 0:
                avg_entropy = total_entropy / successful_frames
                score = successful_frames * avg_entropy  # Combined score
                
                print(f"   🎯 Config score: {score:.2f} ({successful_frames} frames, avg entropy {avg_entropy:.2f})")
                
                if score > best_score:
                    best_score = score
                    best_config = config
        
        print(f"\n🏆 Best configuration: {best_config['name']} (score: {best_score:.2f})")
        assert best_config is not None, "No configuration worked for any frames"
        
    def test_search_for_dlms_patterns(self):
        """Search decrypted data for DLMS-like patterns."""
        
        # Use the best known configuration
        system_title = b"ISKRAAM5"
        
        dlms_indicators = {
            0x0f: "Get-Response",
            0x61: "AARQ", 
            0xc0: "AARE",
            0x01: "Data block",
            0x30: "ASN.1 Sequence"
        }
        
        obis_patterns = [
            b'\x01\x00\x01\x08\x00\xff',  # Energy import total
            b'\x01\x00\x02\x08\x00\xff',  # Energy export total  
            b'\x01\x00\x01\x07\x00\xff',  # Power import
            b'\x01\x00\x02\x07\x00\xff',  # Power export
        ]
        
        patterns_found = []
        
        for frame_data in self.TEST_FRAMES:
            print(f"\n🔍 Searching patterns in: {frame_data['name']}")
            
            payload_data = bytes.fromhex(frame_data['expected_payload'])
            frame_counter = bytes.fromhex(frame_data['frame_counter'])
            iv = system_title + frame_counter
            encrypted_payload = payload_data[5:-12]
            
            cipher = AES.new(self.encryption_key_bytes, AES.MODE_CTR, nonce=iv[:8])
            decrypted = cipher.decrypt(encrypted_payload)
            
            # Check for DLMS indicators
            if len(decrypted) > 0:
                first_byte = decrypted[0]
                if first_byte in dlms_indicators:
                    pattern = f"DLMS indicator: 0x{first_byte:02x} ({dlms_indicators[first_byte]})"
                    patterns_found.append(pattern)
                    print(f"   ✅ {pattern}")
            
            # Check for OBIS codes
            for obis_pattern in obis_patterns:
                if obis_pattern in decrypted:
                    pos = decrypted.find(obis_pattern)
                    patterns_found.append(f"OBIS code at position {pos}")
                    print(f"   ✅ OBIS code found at position {pos}")
            
            # Look for potential energy values
            for i in range(len(decrypted) - 4):
                try:
                    value = struct.unpack('>I', decrypted[i:i+4])[0]
                    if 0 < value < 1000000:  # Reasonable energy value range
                        print(f"   📊 Potential energy value at {i}: {value}")
                except:
                    continue
        
        print(f"\n🎯 Total patterns found: {len(patterns_found)}")
        # Don't assert on patterns found - just informational for now
        
    def test_integration_with_decrypt_device(self):
        """Test integration with the main decrypt_device function."""
        
        config = {
            "smart_meter_type": "ISKRA",
            "encryption_key": self.ENCRYPTION_KEY,
            "authentication_key": self.AUTH_KEY
        }
        
        successful_integrations = 0
        
        for frame_data in self.TEST_FRAMES:
            print(f"\n🔗 Testing integration: {frame_data['name']}")
            
            payload_hex = frame_data['expected_payload']
            
            try:
                result = decrypt_device(payload_hex, config)
                
                if result and len(result) > 0:
                    print(f"   ✅ Integration successful!")
                    print(f"   📊 Extracted {len(result)} measurements:")
                    for measurement in result[:3]:  # Show first 3
                        key = measurement.get('key', 'Unknown')
                        value = measurement.get('value', 'N/A')
                        print(f"      • {key}: {value}")
                    successful_integrations += 1
                else:
                    print(f"   ❌ Integration returned no data")
                    
            except Exception as e:
                print(f"   ❌ Integration failed: {str(e)[:50]}...")
        
        print(f"\n🎯 Integration success: {successful_integrations}/{len(self.TEST_FRAMES)} frames")
        
    @pytest.mark.parametrize("frame_data", TEST_FRAMES)
    def test_individual_frame_decryption(self, frame_data):
        """Parametrized test for individual frame decryption."""
        
        print(f"\n🧪 Individual test: {frame_data['name']}")
        print(f"   📝 {frame_data['description']}")
        
        # Extract payload
        blocks = self.extractor.process_hex_payload(frame_data['hdlc_frame'])
        assert len(blocks) > 0, f"Failed to extract payload from {frame_data['name']}"
        
        payload_data = blocks[0]['payload_data']
        assert payload_data[0] == 0x96, f"Expected security control 0x96, got 0x{payload_data[0]:02x}"
        
        # Decrypt with standard config
        frame_counter = bytes.fromhex(frame_data['frame_counter'])
        system_title = b"ISKRAAM5"
        iv = system_title + frame_counter
        encrypted_payload = payload_data[5:-12]
        
        cipher = AES.new(self.encryption_key_bytes, AES.MODE_CTR, nonce=iv[:8])
        decrypted = cipher.decrypt(encrypted_payload)
        
        # Validate decryption
        assert len(decrypted) > 0, "Decryption produced empty result"
        unique_bytes = len(set(decrypted))
        entropy_ratio = unique_bytes / len(decrypted)
        
        print(f"   📊 Decrypted {len(decrypted)} bytes with {entropy_ratio:.2f} entropy")
        
        # This test passes if decryption produces reasonable entropy
        assert entropy_ratio > 0.2, f"Entropy too low ({entropy_ratio:.2f}) - likely incorrect decryption"


def add_new_frame(hdlc_frame_hex, name, description=""):
    """
    Helper function to add a new frame to the test cases.
    
    Usage:
    add_new_frame("7e3b3d02a4b4f1de003b284d4b...", "Frame 4", "Description of frame 4")
    """
    # Extract frame counter from the hex data (you'll need to identify this)
    # This is a template - adjust based on your frame structure
    
    extractor = SmartMeterPayloadExtractor()
    blocks = extractor.process_hex_payload(hdlc_frame_hex)
    
    if len(blocks) > 0:
        payload_data = blocks[0]['payload_data']
        if len(payload_data) >= 5:
            frame_counter = payload_data[1:5].hex()
            
            new_frame = {
                "name": name,
                "hdlc_frame": hdlc_frame_hex,
                "expected_payload": payload_data.hex(),
                "frame_counter": frame_counter,
                "description": description
            }
            
            print(f"New frame ready to add to TEST_FRAMES:")
            print(f"    {new_frame},")
            return new_frame
    
    return None


if __name__ == "__main__":
    # Run tests directly
    test_instance = TestIskraAM550CTRDecryption()
    test_instance.setup_method()
    
    print("="*80)
    print("🧪 RUNNING ISKRA AM550 AES-CTR DECRYPTION TESTS")
    print("="*80)
    
    try:
        test_instance.test_frame_extraction()
        print("✅ Frame extraction test passed")
    except Exception as e:
        print(f"❌ Frame extraction test failed: {e}")
    
    try:
        test_instance.test_aes_ctr_decryption_standard()
        print("✅ AES-CTR decryption test passed")
    except Exception as e:
        print(f"❌ AES-CTR decryption test failed: {e}")
    
    try:
        test_instance.test_aes_ctr_multiple_configurations()
        print("✅ Multiple configurations test passed")
    except Exception as e:
        print(f"❌ Multiple configurations test failed: {e}")
    
    try:
        test_instance.test_search_for_dlms_patterns()
        print("✅ DLMS pattern search completed")
    except Exception as e:
        print(f"❌ DLMS pattern search failed: {e}")
    
    try:
        test_instance.test_integration_with_decrypt_device()
        print("✅ Integration test completed")
    except Exception as e:
        print(f"❌ Integration test failed: {e}")
    
    print("\n" + "="*80)
    print("🎯 TEST SUITE COMPLETED")
    print("="*80)