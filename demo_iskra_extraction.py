#!/usr/bin/env python3
"""
Demonstration of Iskra AM550 data extraction without encryption keys.
Shows how Security Suite 5 (authentication-only) data can be extracted.
"""

from app.energy_agent.smart_meter_reader.dhlc_blocks import SmartMeterPayloadExtractor

def demo_iskra_suite5_extraction():
    """
    Shows how to extract data from Iskra AM550 Security Suite 5 frames.
    These frames use authentication-only, not encryption.
    """
    
    print("="*80)
    print("🔓 ISKRA AM550 SECURITY SUITE 5 DATA EXTRACTION")
    print("="*80)
    
    # Use your actual log data
    log_file = "/home/jeckel/develop/rddl/energyagent/tomsframes.log"
    
    try:
        with open(log_file, 'r') as f:
            lines = [line.strip() for line in f.readlines() if line.strip()]
        
        print(f"📄 Processing data from: {log_file}")
        print(f"📏 Found {len(lines)} HDLC frames")
        
        # Process each frame individually  
        extractor = SmartMeterPayloadExtractor()
        all_blocks = []
        
        for i, hex_frame in enumerate(lines[:5], 1):  # Process first 5 frames
            print(f"\n🔍 Processing Frame {i}:")
            print(f"   📏 Length: {len(hex_frame)} characters")
            
            # Check if this looks like an HDLC frame
            if hex_frame.startswith('7e') and hex_frame.endswith('ff'):
                print(f"   ✅ Valid HDLC frame (7E...FF)")
                
                # Process this single frame
                blocks = extractor.process_hex_payload(hex_frame)
                all_blocks.extend(blocks)
        
        print(f"\n🔍 ANALYSIS RESULTS:")
        print(f"   • Total blocks extracted: {len(all_blocks)}")
        
        for i, block in enumerate(all_blocks[:3], 1):  # Show first 3 blocks
            print(f"\n📋 Block {i}:")
            print(f"   • Size: {len(block['payload_data'])} bytes")
            print(f"   • Security Control: 0x{block['payload_data'][0]:02x}")
            
            # Check if this is Suite 5
            security_control = block['payload_data'][0]
            security_suite = (security_control >> 2) & 0x1F
            security_level = security_control & 0x03
            
            if security_suite == 5 and security_level == 1:
                print(f"   ✅ SUITE 5 DETECTED - Authentication Only!")
                print(f"   🔓 Payload is NOT encrypted!")
                
                # Extract unencrypted payload
                payload = block['payload_data'][13:-12]  # Skip header, auth tag
                print(f"   📊 Unencrypted payload: {len(payload)} bytes")
                print(f"   🔢 First 32 bytes: {payload[:32].hex()}")
                
                # Look for DLMS structure markers
                if payload.startswith(b'\x0f'):
                    print(f"   ✅ DLMS GET-Response detected!")
                    print(f"   📈 Energy data should be accessible!")
            else:
                print(f"   ⚠️  Suite {security_suite}, Level {security_level}")
        
        print(f"\n💡 NEXT STEPS:")
        print(f"   1. Parse the unencrypted DLMS payload")
        print(f"   2. Extract OBIS codes and values")
        print(f"   3. No decryption keys needed!")
        
    except FileNotFoundError:
        print(f"❌ File not found: {log_file}")
        print(f"   Use any of your .log files with Iskra data")
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    demo_iskra_suite5_extraction()