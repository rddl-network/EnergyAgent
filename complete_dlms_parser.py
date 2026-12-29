#!/usr/bin/env python3

"""
Complete DLMS-UA parser for Iskra AM550 - handling the full protocol stack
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

class DLMSParser:
    """Complete DLMS-UA parser"""
    
    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0
        self.results = []
        
    def parse(self) -> Dict:
        """Parse the complete DLMS frame"""
        
        print(f"🔍 PARSING DLMS-UA DATA ({len(self.data)} bytes)")
        print(f"Raw hex: {self.data.hex()}")
        
        result = {
            'total_length': len(self.data),
            'apdu_type': None,
            'attributes': [],
            'measurements': [],
            'errors': []
        }
        
        try:
            # Check for DLMS APDU header
            if self.pos < len(self.data):
                apdu_tag = self.data[self.pos]
                print(f"   APDU Tag: 0x{apdu_tag:02x}")
                result['apdu_type'] = apdu_tag
                
                if apdu_tag in [0xC0, 0xC1, 0xC4]:  # Common DLMS APDU types
                    self.pos += 1
                    result.update(self.parse_dlms_apdu())
                else:
                    # Try to parse as raw COSEM data
                    result.update(self.parse_raw_data())
                    
        except Exception as e:
            result['errors'].append(f"Parsing error: {e}")
            print(f"❌ Parsing error: {e}")
            
        return result
    
    def parse_dlms_apdu(self) -> Dict:
        """Parse DLMS APDU content"""
        
        result = {'type': 'dlms_apdu', 'content': []}
        
        print(f"   📋 Parsing DLMS APDU from position {self.pos}")
        
        while self.pos < len(self.data):
            try:
                element = self.parse_element()
                if element:
                    result['content'].append(element)
                    
                    # Look for OBIS codes and values
                    if 'obis' in element:
                        print(f"      🎯 Found OBIS: {element['obis']}")
                    if 'value' in element:
                        value = element['value']
                        if isinstance(value, (int, float)):
                            if abs(value - 16384) < 100:
                                print(f"      🎯 POTENTIAL 16384 MATCH: {value}")
                            elif abs(value - 0.12) < 0.01:
                                print(f"      🎯 POTENTIAL 0.12 MATCH: {value}")
                else:
                    self.pos += 1  # Skip unknown byte
                    
            except Exception as e:
                print(f"      ⚠️  Element parsing error at pos {self.pos}: {e}")
                self.pos += 1
                
        return result
    
    def parse_raw_data(self) -> Dict:
        """Parse as raw data looking for patterns"""
        
        result = {'type': 'raw_data', 'patterns': []}
        
        print(f"   📋 Parsing as raw data")
        
        # Look for specific value patterns
        measurements = self.find_measurement_patterns()
        result['measurements'] = measurements
        
        return result
    
    def parse_element(self) -> Optional[Dict]:
        """Parse a single COSEM element"""
        
        if self.pos >= len(self.data):
            return None
            
        element_type = self.data[self.pos]
        start_pos = self.pos
        self.pos += 1
        
        try:
            if element_type == 0x01:  # Array
                return self.parse_array(start_pos)
            elif element_type == 0x02:  # Structure
                return self.parse_structure(start_pos)
            elif element_type == 0x05:  # Double-long (signed 32-bit)
                return self.parse_double_long(start_pos)
            elif element_type == 0x06:  # Double-long-unsigned (unsigned 32-bit)
                return self.parse_double_long_unsigned(start_pos)
            elif element_type == 0x09:  # Octet-string
                return self.parse_octet_string(start_pos)
            elif element_type == 0x0A:  # Visible-string
                return self.parse_visible_string(start_pos)
            elif element_type == 0x12:  # Long-unsigned (unsigned 16-bit)
                return self.parse_long_unsigned(start_pos)
            elif element_type == 0x18:  # float32
                return self.parse_float32(start_pos)
            elif element_type == 0x19:  # float64
                return self.parse_float64(start_pos)
            else:
                # Unknown type, skip
                return None
                
        except Exception as e:
            print(f"      ❌ Error parsing element 0x{element_type:02x}: {e}")
            return None
    
    def parse_array(self, start_pos: int) -> Dict:
        """Parse COSEM array"""
        
        if self.pos >= len(self.data):
            raise ValueError("Unexpected end of data in array")
            
        length = self.data[self.pos]
        self.pos += 1
        
        print(f"      📋 Array[{length}] at pos {start_pos}")
        
        elements = []
        for i in range(min(length, 20)):  # Limit to prevent excessive parsing
            element = self.parse_element()
            if element:
                elements.append(element)
                
        return {
            'type': 'array',
            'position': start_pos,
            'length': length,
            'elements': elements
        }
    
    def parse_structure(self, start_pos: int) -> Dict:
        """Parse COSEM structure"""
        
        if self.pos >= len(self.data):
            raise ValueError("Unexpected end of data in structure")
            
        length = self.data[self.pos]
        self.pos += 1
        
        print(f"      📋 Structure[{length}] at pos {start_pos}")
        
        elements = []
        for i in range(min(length, 10)):  # Limit to prevent excessive parsing
            element = self.parse_element()
            if element:
                elements.append(element)
                
        return {
            'type': 'structure',
            'position': start_pos,
            'length': length,
            'elements': elements
        }
    
    def parse_double_long_unsigned(self, start_pos: int) -> Dict:
        """Parse unsigned 32-bit value"""
        
        if self.pos + 4 > len(self.data):
            raise ValueError("Unexpected end of data in double-long-unsigned")
            
        value = struct.unpack('>I', self.data[self.pos:self.pos+4])[0]
        self.pos += 4
        
        print(f"      🔢 Double-long-unsigned: {value} at pos {start_pos}")
        
        # Check for target values
        if abs(value - 16384) < 100:
            print(f"         🎯 CLOSE TO TARGET 16384!")
        
        return {
            'type': 'double-long-unsigned',
            'position': start_pos,
            'value': value
        }
    
    def parse_double_long(self, start_pos: int) -> Dict:
        """Parse signed 32-bit value"""
        
        if self.pos + 4 > len(self.data):
            raise ValueError("Unexpected end of data in double-long")
            
        value = struct.unpack('>i', self.data[self.pos:self.pos+4])[0]
        self.pos += 4
        
        print(f"      🔢 Double-long: {value} at pos {start_pos}")
        
        # Check for target values
        if abs(value - 16384) < 100:
            print(f"         🎯 CLOSE TO TARGET 16384!")
        
        return {
            'type': 'double-long',
            'position': start_pos,
            'value': value
        }
    
    def parse_long_unsigned(self, start_pos: int) -> Dict:
        """Parse unsigned 16-bit value"""
        
        if self.pos + 2 > len(self.data):
            raise ValueError("Unexpected end of data in long-unsigned")
            
        value = struct.unpack('>H', self.data[self.pos:self.pos+2])[0]
        self.pos += 2
        
        print(f"      🔢 Long-unsigned: {value} at pos {start_pos}")
        
        # Check for target values
        if abs(value - 16384) < 100:
            print(f"         🎯 CLOSE TO TARGET 16384!")
        
        return {
            'type': 'long-unsigned',
            'position': start_pos,
            'value': value
        }
    
    def parse_float32(self, start_pos: int) -> Dict:
        """Parse 32-bit float"""
        
        if self.pos + 4 > len(self.data):
            raise ValueError("Unexpected end of data in float32")
            
        value = struct.unpack('>f', self.data[self.pos:self.pos+4])[0]
        self.pos += 4
        
        print(f"      🔢 Float32: {value} at pos {start_pos}")
        
        # Check for target values
        if abs(value - 0.12) < 0.01:
            print(f"         🎯 CLOSE TO TARGET 0.12!")
        
        return {
            'type': 'float32',
            'position': start_pos,
            'value': value
        }
    
    def parse_float64(self, start_pos: int) -> Dict:
        """Parse 64-bit float"""
        
        if self.pos + 8 > len(self.data):
            raise ValueError("Unexpected end of data in float64")
            
        value = struct.unpack('>d', self.data[self.pos:self.pos+8])[0]
        self.pos += 8
        
        print(f"      🔢 Float64: {value} at pos {start_pos}")
        
        # Check for target values
        if abs(value - 0.12) < 0.01:
            print(f"         🎯 CLOSE TO TARGET 0.12!")
        
        return {
            'type': 'float64',
            'position': start_pos,
            'value': value
        }
    
    def parse_octet_string(self, start_pos: int) -> Dict:
        """Parse octet string (might contain OBIS code)"""
        
        if self.pos >= len(self.data):
            raise ValueError("Unexpected end of data in octet-string")
            
        length = self.data[self.pos]
        self.pos += 1
        
        if self.pos + length > len(self.data):
            raise ValueError("Unexpected end of data in octet-string content")
            
        value = self.data[self.pos:self.pos+length]
        self.pos += length
        
        print(f"      📝 Octet-string[{length}]: {value.hex()} at pos {start_pos}")
        
        # Check if this is an OBIS code (6 bytes)
        obis_code = None
        if length == 6:
            obis_code = f"{value[0]}.{value[1]}.{value[2]}.{value[3]}.{value[4]}.{value[5]}"
            print(f"         🎯 OBIS Code: {obis_code}")
        
        return {
            'type': 'octet-string',
            'position': start_pos,
            'length': length,
            'value': value,
            'obis': obis_code
        }
    
    def parse_visible_string(self, start_pos: int) -> Dict:
        """Parse visible string"""
        
        if self.pos >= len(self.data):
            raise ValueError("Unexpected end of data in visible-string")
            
        length = self.data[self.pos]
        self.pos += 1
        
        if self.pos + length > len(self.data):
            raise ValueError("Unexpected end of data in visible-string content")
            
        value = self.data[self.pos:self.pos+length].decode('ascii', errors='ignore')
        self.pos += length
        
        print(f"      📝 Visible-string: '{value}' at pos {start_pos}")
        
        return {
            'type': 'visible-string',
            'position': start_pos,
            'length': length,
            'value': value
        }
    
    def find_measurement_patterns(self) -> List[Dict]:
        """Look for measurement patterns in the data"""
        
        measurements = []
        
        # Look for common patterns where values might be stored
        for i in range(len(self.data) - 8):
            
            # Pattern 1: OBIS code (6 bytes) followed by value
            if i + 10 < len(self.data):
                # Check if first 6 bytes look like OBIS (reasonable values)
                obis_candidate = self.data[i:i+6]
                if (obis_candidate[0] <= 10 and obis_candidate[1] <= 20 and 
                    obis_candidate[2] <= 10 and obis_candidate[3] <= 10):
                    
                    obis_str = f"{obis_candidate[0]}.{obis_candidate[1]}.{obis_candidate[2]}.{obis_candidate[3]}.{obis_candidate[4]}.{obis_candidate[5]}"
                    
                    # Check if it's one of our target OBIS codes
                    if obis_str.startswith("1.8.0") or obis_str.startswith("1.7.0"):
                        print(f"   🎯 Found target OBIS {obis_str} at position {i}")
                        
                        # Look for value after OBIS code
                        value_pos = i + 6
                        if value_pos + 4 <= len(self.data):
                            # Try different value interpretations
                            val32_be = struct.unpack('>I', self.data[value_pos:value_pos+4])[0]
                            val32_le = struct.unpack('<I', self.data[value_pos:value_pos+4])[0]
                            val_float = struct.unpack('>f', self.data[value_pos:value_pos+4])[0]
                            
                            measurements.append({
                                'obis': obis_str,
                                'position': i,
                                'value_32be': val32_be,
                                'value_32le': val32_le,
                                'value_float': val_float
                            })
                            
                            print(f"      Values: 32BE={val32_be}, 32LE={val32_le}, float={val_float:.6f}")
        
        return measurements

def analyze_complete_frame(frame_name: str, frame_hex: str) -> None:
    """Complete analysis of a frame"""
    
    print(f"\n{'='*20} {frame_name} {'='*20}")
    
    try:
        decrypted = decrypt_iskra_frame(frame_hex)
        parser = DLMSParser(decrypted)
        result = parser.parse()
        
        print(f"\n📊 PARSING SUMMARY:")
        print(f"   APDU Type: 0x{result.get('apdu_type', 0):02x}")
        print(f"   Content elements: {len(result.get('content', []))}")
        print(f"   Measurements found: {len(result.get('measurements', []))}")
        print(f"   Errors: {len(result.get('errors', []))}")
        
        if result.get('measurements'):
            print(f"\n🎯 MEASUREMENTS:")
            for measurement in result['measurements']:
                print(f"   {measurement}")
        
    except Exception as e:
        print(f"❌ Error analyzing {frame_name}: {e}")

if __name__ == "__main__":
    test_frames = [
        ("Frame 1", "96aa955737ab678a79a25a61dbd5b3ea67d2242b8627d2959b653af05440b345e3386cc5b04e5451a011b72038cf4492f5d304a2cd92caa58c932e2c"),
        ("Frame 2", "96b220abe2e6f470b09c8a18a46d3da74ee745dfbbd24b845455132aba6133ca9328cc833ab7964b65b35ece721e882dc42d9cec3537d04cf9a15b"),
        ("Frame 3", "96bae64d625626667b0cb676fbdacb45713f62236aa8f43966d6b62166b88da5925429f225e75bf26b330f0a71a0d4a34c6d3a214491236c1a79ab")
    ]
    
    print("🚀 COMPLETE DLMS-UA ANALYSIS FOR TARGET VALUES")
    print("=" * 70)
    
    for frame_name, frame_hex in test_frames:
        analyze_complete_frame(frame_name, frame_hex)
    
    print(f"\n🎯 SEARCH SUMMARY:")
    print(f"   Looking for: 16384 (OBIS 1.8.0) and 0.12 (OBIS 1.7.0)")
    print(f"   Multiple parsing approaches used to find target values")