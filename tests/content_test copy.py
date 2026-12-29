


import pytest
from app.energy_agent.smart_meter_reader.mbus_reader import MbusReader
from app.energy_agent.smart_meter_reader.mbus_frame import DLMSFrame
from app.energy_agent.hdlc import HDLCParser  
from app.energy_agent.smart_meter_reader.dhlc_blocks import SmartMeterPayloadExtractor
from app.energy_agent.smart_meter_reader.dlms_parser import DSMRParser
from app.energy_agent.smart_meter_reader.obis_analyzer import OBISAnalyzer
#I received this frameset from a iskra am550 smart meter via the d0 interface:


payloads = [
    "95fbcaac076c84d2557fda55449973bdd9c8469c126b4e9def9220040b30f722dc942aca4a7bbab6ea5d0e287532ed475156e2b1e838d602dd30ce9563aabcf2182bdd1e977984d364906b5e35231d469aec465aa429d9a632b04dc2cec50025be3bb5a471270ad7b4d9e9a64ced06d7776431db91958381610ed0a437dcf46489a6ee3044ae9176311dafb57f0e81ab3526c4012d26da555f8f316190ab6533414eb29dfa1469b749ce6a9cfb95c3ec4a50257177275da50e4a34416274d794ac6f1da6d5a252d3d235c76e16b900ca365a393bea5128d705c17c18e7f6b8190db408f3d697edf995533913c9f4bae952b79f4c24e5e75590343d54aaa8432509d6039c78aa46426521b0540126491dea2817f78a9016284f5f6a1872aa79e3fd96251a95d3045f501b0920a3ee2a43379895d53f3734a267f75b4eb62edb5dec3b590ca5e594aaa435bbae347028516c9fcffa9de2cd2df9ab27f438af3395e2f69a6fce87ad7cec66ccdda0d9a9c56513e9d48fa1d70d6b1c7170ba954a2e48942ca57957cbe669190581e1d212eb6c30266d6836cf3e9579a2a74737968aeba2a5a53fdca62dbe557acda029aa879d10df0a4f96a457970f4ab906be0cf77073f6f0abc9eb52b96b6a3a8944f581bc940995f796895ee699d4b15aab3aaa5c8772dc64af4e8da5356a5376b62b39b6d280cfb3b85fb694a9955666743a54315e6e97a2619c07d7938995f57618b2330eb609a58934e895795cf691d8422b2f301c52cdf30e96201d49d06e69c1691daff408a753a886ca40a7a960c50765fd4f2912ddce459a3572ccec0a2bb6713d95463cedcb3ba88161bb753c1b859df614f4f243d7cae56acd36a68a082523d864702edc86aaa94f5fab95639528f748d583595ae5842ac767bbafe99525af55e5c044f76a648245064b56eedd6253a813901345f6b0afa6994bfaa7d76eab7136629f0561d2f2b7ab03be641e1bb72a9b47aa1957954ddb657f30f6464ec2765ce7b22dcc2cd78a381b1c2cc1c25659d0bcc8bd622be2efe39d7797c701db737ca08e3b4e56171f478dfcde09079593fa71b0a7d53dc50bb62fadf9f315eed176ab32a7ed21dd0386b6a208fa2e222f4c2ed701afd81201d5165bed0dae63007815256295f74dbc59fead5abe0b0ea92be4aba9124f83686b2187166b767757a6a25c64cb0d30478d743a3867d2c599d052007a3a1f865fd843d9871ee3c25e53db3c4f2a289557a3778869cba55521ea2c6e29723ccc945ea8da1b3c56aaf2f9372aa1c3319a260b86a9a8523b3ddeec19d41b9265dd964114a8c2b1602f25b9559557fa79ef5140475905154c3dd33505d2158a304537fa099eb65b402aeefc348c0327c6040969cf4f2c6ae040b9b436152df057b5d4b49df05010950774da31fa464a1547a844ac2346b805efa86ca3d58aa66ddc4b65671ea80c17edbd893cca51cb50052229b1529e489af52483ae26ed65ba1095f7f321d96b50d725b72ce2a188174dcd11c38e2de72f3c6a9c6e03178b976ee60b76afe901d31689456b5147612c099156db8df56a44edf39a4f95c7693b230e90c55acc5fe33988c8e98c87227f9c3431bdc30ebde8bb7c0c6a6b67bf9dc242910f4cafa311a32ae561372512d21e184c15db53cf955e6771f42915115cb9e1beb3e7cab48c373b9511fe16b44f36639786c94eddb74c0288abc80aab8ba6735905af0b36918be53a47afe48e6d19cb88b571d8b3dda537218d0255",
]

def test_block_extraction():
    for payload in payloads:
        parser = DSMRParser()
        result = parser.parse_frame(payload)
        parser.print_parsed_data(result)
        
        # Enhanced DLMS structure analysis
        analyzer = OBISAnalyzer()
        block_results = analyzer.analyze_block(bytes.fromhex(payload))
        
        # Print frame structure analysis first
        print("\n" + "="*70)
        print("FRAME STRUCTURE ANALYSIS")
        print("="*70)
        
        raw_data = bytes.fromhex(payload)
        print(f"Total Frame Size: {len(raw_data)} bytes")
        
        # Analyze frame structure
        if len(raw_data) >= 14:
            security_byte = raw_data[0]
            system_title = raw_data[1:9] 
            frame_counter = raw_data[9:13]
            
            print(f"Security Control: 0x{security_byte:02x}")
            print(f"System Title: {system_title.hex()}")
            print(f"Frame Counter: {frame_counter.hex()}")
            
            if security_byte == 0x95:
                print("🔒 ENCRYPTED FRAME DETECTED (AES-GCM)")
                print("   - Cannot parse DLMS structures until decrypted")
                print("   - Need proper AES key for decryption")
                
                # Show encrypted payload structure
                if len(raw_data) >= 26:  # Header + at least 12 bytes auth tag
                    auth_tag = raw_data[-12:]
                    encrypted_payload = raw_data[13:-12]
                    print(f"   - Encrypted Payload: {len(encrypted_payload)} bytes")
                    print(f"   - Authentication Tag: {auth_tag.hex()}")
                    print(f"   - First 32 bytes of encrypted data: {encrypted_payload[:32].hex()}...")
                    
                    # Try to identify potential decrypted structure patterns
                    print("\n--- ENCRYPTED PAYLOAD ANALYSIS ---")
                    print("❌ The following DLMS structures are FALSE POSITIVES from encrypted data:")
            else:
                print("✅ UNENCRYPTED FRAME - Safe to parse DLMS structures")
        
        # Print detailed DLMS structure information with warnings for encrypted data
        print(f"\n--- DLMS STRUCTURE ANALYSIS ---")
        
        if block_results['dlms_structures']:
            if raw_data[0] == 0x95:
                print("⚠️  WARNING: Frame is encrypted - DLMS structures below are likely false positives!")
                print("⚠️  Decrypt the frame first for accurate DLMS parsing.")
                print()
            
            print(f"Found {len(block_results['dlms_structures'])} potential DLMS structures:")
            
            # Only show first few structures for encrypted data to avoid spam
            max_structures = 3 if raw_data[0] == 0x95 else len(block_results['dlms_structures'])
            
            for i, struct in enumerate(block_results['dlms_structures'][:max_structures], 1):
                print(f"\n--- Structure #{i} ---")
                print(f"Type: {struct['type']}")
                print(f"Tag: {struct['tag']}")
                print(f"Position: {struct['position']}")
                print(f"Length: {struct['length']} bytes")
                
                # Limit raw value display for encrypted data
                raw_value = struct['raw_value']
                if len(raw_value) > 64:
                    raw_value = raw_value[:64] + "..."
                print(f"Raw Value: {raw_value}")
                print(f"Parsed Value: {struct['parsed_value']}")
                
                # Additional context-aware analysis
                context_info = _analyze_dlms_context(struct, raw_data)
                if context_info:
                    print(f"Context: {context_info}")
            
            if raw_data[0] == 0x95 and len(block_results['dlms_structures']) > max_structures:
                remaining = len(block_results['dlms_structures']) - max_structures
                print(f"\n... and {remaining} more structures (hidden due to encryption)")
        
        else:
            print("No DLMS structures found in this block.")
        
        # Encryption status
        print(f"\n--- ENCRYPTION ANALYSIS ---")
        enc_info = block_results['encryption_info']
        print(f"Is Encrypted: {enc_info['is_encrypted']}")
        print(f"DLMS AES-GCM: {enc_info['dlms_aes_gcm']}")
        print(f"Randomness Score: {enc_info['randomness_score']:.3f}")
        if enc_info['encryption_indicators']:
            print(f"Indicators: {', '.join(enc_info['encryption_indicators'])}")
        
        # Recommendations
        print(f"\n--- RECOMMENDATIONS ---")
        if enc_info['dlms_aes_gcm']:
            print("1. 🔑 Implement AES-GCM decryption with proper key")
            print("2. 📋 Use system title + frame counter as Additional Authenticated Data (AAD)")
            print("3. 🔓 After decryption, re-run DLMS structure analysis")
            print("4. 📊 Then parse OBIS codes for energy measurements")
        else:
            print("1. ✅ Frame is not encrypted - safe to parse directly")
            print("2. 🔍 Look for OBIS codes in the payload")
            print("3. 📊 Extract energy measurements from DLMS structures")
        
        print(f"\n--- SUMMARY ---")
        summary = block_results['summary']
        print(f"Block Size: {block_results['block_size']} bytes")
        print(f"Analysis Status: {'⚠️ Encrypted - Limited Analysis' if enc_info['dlms_aes_gcm'] else '✅ Full Analysis Available'}")
        print(f"Confidence: {summary['analysis_confidence']}")
        
        # Decryption section for encrypted frames
        if enc_info['dlms_aes_gcm']:
            print(f"\n" + "="*70)
            print("🔓 DECRYPTION SECTION")
            print("="*70)
            
            # Add your AES key here (32 hex characters)
            # Get this key from your Iskra AM550 energy provider
            YOUR_AES_KEY = "5913F89BDEDBF557D3A2C85442856C98"  # Example: "A78F4624621DE5EB8A96DA779E08109C"
            
            # Alternative keys to try (add your keys here)
            KEYS_TO_TRY = [
                "A78F4624621DE5EB8A96DA779E08109C",  # Example from DLMS spec
                "00000000000000000000000000000000",  # All zeros
                "",  # Add your key here
                "",  # Add alternative keys here
            ]
            
            print("🔑 Trying decryption with provided keys...")
            
            decryption_successful = False
            
            # Try the main key first
            if YOUR_AES_KEY and len(YOUR_AES_KEY) == 32:
                print(f"\n--- Trying YOUR_AES_KEY: {YOUR_AES_KEY[:8]}... ---")
                decrypt_result = analyzer.decrypt_dlms_frame(payload, YOUR_AES_KEY)
                
                if "success" in decrypt_result and decrypt_result["success"]:
                    print("✅ DECRYPTION SUCCESSFUL!")
                    decryption_successful = True
                    _display_decrypted_results(decrypt_result)
                else:
                    print(f"❌ Decryption failed: {decrypt_result.get('error', 'Unknown error')}")
            
            # Try alternative keys if main key didn't work
            if not decryption_successful:
                for i, key in enumerate(KEYS_TO_TRY):
                    if key and len(key) == 32 and key != YOUR_AES_KEY:
                        print(f"\n--- Trying alternative key #{i+1}: {key[:8]}... ---")
                        decrypt_result = analyzer.decrypt_dlms_frame(payload, key)
                        
                        if "success" in decrypt_result and decrypt_result["success"]:
                            print("✅ DECRYPTION SUCCESSFUL!")
                            decryption_successful = True
                            _display_decrypted_results(decrypt_result)
                            break
                        else:
                            print(f"❌ Failed: {decrypt_result.get('error', 'Unknown error')}")
            
            if not decryption_successful:
                print(f"\n❌ No successful decryption with provided keys")
                print(f"💡 To decrypt your frame:")
                print(f"   1. Get the correct AES key from your energy provider")
                print(f"   2. Add it to YOUR_AES_KEY variable above")
                print(f"   3. Re-run this test")
                
                # Show decryption guidance
                guidance = analyzer.analyze_encrypted_frame(payload)
                print(f"\n--- DECRYPTION PARAMETERS ---")
                decrypt_info = guidance['decryption_info']
                print(f"IV (hex): {decrypt_info['initialization_vector']}")
                print(f"AAD (hex): {decrypt_info['additional_authenticated_data']}")
                print(f"Auth Tag: {guidance['frame_info']['authentication_tag']}")
        


def _display_decrypted_results(decrypt_result):
    """Display detailed results from successful decryption"""
    
    print(f"🎉 Decrypted payload size: {decrypt_result['decrypted_size']} bytes")
    print(f"📝 Decrypted payload (first 128 chars): {decrypt_result['decrypted_payload'][:128]}...")
    
    dlms_analysis = decrypt_result['dlms_analysis']
    summary = dlms_analysis['summary']
    
    print(f"\n--- DECRYPTED DLMS ANALYSIS ---")
    print(f"OBIS Codes Found: {summary['obis_codes_found']}")
    print(f"DLMS Structures Found: {summary['dlms_structures_found']}")
    print(f"Energy Measurements Found: {summary['energy_measurements_found']}")
    print(f"Analysis Confidence: {summary['analysis_confidence']}")
    
    # Show OBIS codes
    if dlms_analysis['obis_codes']:
        print(f"\n🏷️  OBIS CODES FOUND:")
        for obis in dlms_analysis['obis_codes']:
            print(f"   {obis['code']}: {obis['description']} ({obis['encoding']})")
    
    # Show key DLMS structures
    if dlms_analysis['dlms_structures']:
        print(f"\n📊 KEY DLMS STRUCTURES:")
        
        # Prioritize important structures
        important_types = ['date-time', 'double-long-unsigned', 'octet-string', 'visible-string']
        shown_count = 0
        
        for struct_type in important_types:
            matching_structs = [s for s in dlms_analysis['dlms_structures'] if s['type'] == struct_type]
            for struct in matching_structs[:2]:  # Show max 2 of each type
                print(f"   {struct['type']} at pos {struct['position']}: {struct['parsed_value']}")
                shown_count += 1
                if shown_count >= 8:  # Limit total display
                    break
            if shown_count >= 8:
                break
        
        remaining = len(dlms_analysis['dlms_structures']) - shown_count
        if remaining > 0:
            print(f"   ... and {remaining} more structures")
    
    # Show energy measurements
    if dlms_analysis['energy_values']:
        print(f"\n⚡ ENERGY MEASUREMENTS:")
        for i, measurement in enumerate(dlms_analysis['energy_values'][:5]):  # Show first 5
            print(f"   {measurement['value']} {measurement['unit_guess']} (type: {measurement['type']})")
        
        if len(dlms_analysis['energy_values']) > 5:
            remaining = len(dlms_analysis['energy_values']) - 5
            print(f"   ... and {remaining} more measurements")
    
    print(f"\n✨ SUCCESS! Your encrypted DLMS frame has been decrypted and analyzed!")

def _analyze_dlms_context(struct: dict, raw_data: bytes) -> str:
    """Provide context-aware analysis of DLMS structures"""
    struct_type = struct['type']
    parsed_value = struct['parsed_value']
    position = struct['position']
    
    context_info = []
    
    # Analyze based on structure type
    if struct_type == 'date-time':
        context_info.append("This is likely a timestamp from the meter")
        if "2025-10-08" in parsed_value:
            context_info.append("Current date detected")
    
    elif struct_type == 'double-long-unsigned':
        try:
            value = int(parsed_value)
            if 1000000 <= value <= 2000000000:
                context_info.append(f"Large value ({value:,}) - possibly energy reading in Wh")
            elif 100 <= value <= 300:
                context_info.append(f"Medium value ({value}) - possibly voltage reading")
            elif 0 <= value <= 100:
                context_info.append(f"Small value ({value}) - possibly current reading")
            elif 0 <= value <= 10000:
                context_info.append(f"Value ({value}) - possibly power reading in W")
        except:
            context_info.append("Could not interpret as numeric value")
    
    elif struct_type == 'octet-string':
        if len(struct['raw_value']) == 24:  # 12 bytes = 24 hex chars
            context_info.append("12-byte octet string - likely DLMS datetime")
        elif len(struct['raw_value']) == 16:  # 8 bytes
            context_info.append("8-byte octet string - possibly system title or identifier")
    
    elif struct_type == 'visible-string' or struct_type == 'utf8-string':
        context_info.append("Text data - possibly meter identification or OBIS description")
    
    elif struct_type == 'array' or struct_type == 'structure':
        context_info.append("Complex data structure - may contain multiple measurements")
    
    elif struct_type == 'compact-array':
        context_info.append("Compact array - optimized storage for repeated data types")
    
    # Check position context
    if position < 20:
        context_info.append("Near frame header")
    elif position > len(raw_data) - 20:
        context_info.append("Near frame end")
    
    return "; ".join(context_info) if context_info else "No specific context identified"
    