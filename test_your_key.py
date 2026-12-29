#!/usr/bin/env python3
"""
Test your encryption key with your Iskra AM550 data.
Insert your key below and run this script to see if decryption works.
"""

from app.energy_agent.smart_meter_reader.dhlc_blocks import SmartMeterPayloadExtractor
from app.energy_agent.energy_decrypter import decrypt_device

def test_your_key():
    """
    Test your encryption key with your actual Iskra data.
    """
    
    print("="*80)
    print("🔑 TESTING YOUR ENCRYPTION KEY")
    print("="*80)
    
    # 🔑 **INSERT YOUR KEY HERE** 
    YOUR_ENCRYPTION_KEY = "5913F89BDEDBF557D3A2C85442856C98"
    YOUR_AUTH_KEY = "5913F89BDEDBF557D3A2C85442856C98"  # Often same as encryption key
    
    # Configuration for your Iskra AM550
    smart_meter_config = {
        "smart_meter_type": "ISKRA",  
        "encryption_key": YOUR_ENCRYPTION_KEY,
        "authentication_key": YOUR_AUTH_KEY
    }
    
    print(f"🔍 Testing with key: {YOUR_ENCRYPTION_KEY[:8]}...{YOUR_ENCRYPTION_KEY[-8:]}")
    
    # Load your actual frame data
    log_file = "/home/jeckel/develop/rddl/energyagent/tomsframes.log"
    
    try:
        with open(log_file, 'r') as f:
            lines = [line.strip() for line in f.readlines() if line.strip()]
        
        print(f"📄 Found {len(lines)} frames in {log_file}")
        
        # Test with first few frames
        extractor = SmartMeterPayloadExtractor()
        success_count = 0
        
        for i, hex_frame in enumerate(lines[:5], 1):
            print(f"\n🔍 Testing Frame {i}:")
            
            if hex_frame.startswith('7e') and hex_frame.endswith('ff'):
                # Extract payload
                blocks = extractor.process_hex_payload(hex_frame)
                
                for block in blocks:
                    if 'payload_data' in block:
                        payload_hex = block['payload_data'].hex()
                        print(f"   📊 Payload: {len(payload_hex)//2} bytes")
                        
                        # Try to decrypt
                        try:
                            decrypted_data = decrypt_device(payload_hex, smart_meter_config)
                            
                            if decrypted_data and len(decrypted_data) > 0:
                                print(f"   ✅ DECRYPTION SUCCESS!")
                                print(f"   📈 Energy data found:")
                                
                                for measurement in decrypted_data[:5]:  # Show first 5 measurements
                                    print(f"      📊 {measurement.get('key', 'Unknown')}: {measurement.get('value', 'N/A')}")
                                
                                success_count += 1
                            else:
                                print(f"   ❌ Decryption failed - check your key")
                                
                        except Exception as e:
                            print(f"   ❌ Decryption error: {str(e)[:50]}...")
        
        print(f"\n" + "="*80)
        if success_count > 0:
            print(f"🎉 SUCCESS! {success_count} frames decrypted successfully!")
            print(f"✅ Your key is working! You can now see energy measurements!")
        else:
            print(f"❌ No successful decryptions. Please check:")
            print(f"   • Is your key correct?")
            print(f"   • Is it 32 hex characters (16 bytes)?")
            print(f"   • Did you get both encryption and authentication keys?")
        print("="*80)
        
    except FileNotFoundError:
        print(f"❌ File not found: {log_file}")
        print(f"   Make sure you have frame data to test with")
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    test_your_key()