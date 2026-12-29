#!/usr/bin/env python3

"""
Comprehensive COSEM/DLMS Data Parser for Iskra AM550
Based on IEC 62056-6-2 (COSEM) and IEC 62056-4-7 (DLMS)
"""

import binascii
from typing import Dict, List, Tuple, Any, Optional
from Crypto.Cipher import AES
from Crypto.Util import Counter

# COSEM Data Types according to IEC 62056-6-2
COSEM_DATA_TYPES = {
    0x00: "null-data",
    0x01: "array", 
    0x02: "structure",
    0x03: "boolean",
    0x04: "bit-string",
    0x05: "double-long",
    0x06: "double-long-unsigned", 
    0x09: "octet-string",
    0x0A: "visible-string",
    0x0F: "integer",
    0x10: "long",
    0x11: "unsigned",
    0x12: "long-unsigned",
    0x15: "long64",
    0x16: "long64-unsigned",
    0x17: "enum",
    0x18: "float32",
    0x19: "float64"
}

class COSEMParser:
    """Parse COSEM/DLMS data structures"""
    
    def __init__(self):
        self.position = 0
        self.data = b''
        self.results = []
        
    def parse_data(self, data: bytes) -> List[Dict]:
        """Parse COSEM encoded data"""
        self.data = data
        self.position = 0
        self.results = []
        
        print(f"🔍 Parsing {len(data)} bytes of COSEM data")
        print(f"Raw hex: {data.hex()}")
        
        try:
            while self.position < len(data) - 1:
                element = self.parse_element()
                if element:
                    self.results.append(element)
                else:
                    # Skip unknown byte
                    self.position += 1
                    
        except Exception as e:
            print(f"⚠️  Parsing stopped at position {self.position}: {e}")
            
        return self.results
    
    def parse_element(self) -> Optional[Dict]:
        """Parse a single COSEM element"""
        if self.position >= len(self.data):
            return None
            
        data_type = self.data[self.position]
        self.position += 1
        
        type_name = COSEM_DATA_TYPES.get(data_type, f"unknown-{data_type:02x}")
        
        print(f"   📋 Position {self.position-1}: Type 0x{data_type:02x} ({type_name})")
        
        try:
            if data_type == 0x01:  # array
                return self.parse_array()
            elif data_type == 0x02:  # structure
                return self.parse_structure()
            elif data_type == 0x03:  # boolean
                return self.parse_boolean()
            elif data_type == 0x05:  # double-long (signed 32-bit)
                return self.parse_double_long()
            elif data_type == 0x06:  # double-long-unsigned (unsigned 32-bit)
                return self.parse_double_long_unsigned()
            elif data_type == 0x09:  # octet-string
                return self.parse_octet_string()
            elif data_type == 0x0A:  # visible-string
                return self.parse_visible_string()
            elif data_type == 0x10:  # long (signed 16-bit)
                return self.parse_long()
            elif data_type == 0x11:  # unsigned (unsigned 8-bit)
                return self.parse_unsigned()
            elif data_type == 0x12:  # long-unsigned (unsigned 16-bit)
                return self.parse_long_unsigned()
            elif data_type == 0x18:  # float32
                return self.parse_float32()
            elif data_type == 0x19:  # float64
                return self.parse_float64()
            else:
                print(f"   ⚠️  Skipping unknown type 0x{data_type:02x}")
                return None
                
        except Exception as e:
            print(f"   ❌ Error parsing type 0x{data_type:02x}: {e}")
            return None
    
    def parse_array(self) -> Dict:
        """Parse COSEM array"""
        if self.position >= len(self.data):
            raise ValueError("Unexpected end of data in array")
            
        length = self.data[self.position]
        self.position += 1
        
        print(f"      📋 Array with {length} elements")
        
        elements = []
        for i in range(length):
            element = self.parse_element()
            if element:
                elements.append(element)
                
        return {
            'type': 'array',
            'length': length,
            'elements': elements
        }
    
    def parse_structure(self) -> Dict:
        """Parse COSEM structure"""
        if self.position >= len(self.data):
            raise ValueError("Unexpected end of data in structure")
            
        length = self.data[self.position]
        self.position += 1
        
        print(f"      📋 Structure with {length} elements")
        
        elements = []
        for i in range(length):
            element = self.parse_element()
            if element:
                elements.append(element)
                
        return {
            'type': 'structure',
            'length': length,
            'elements': elements
        }
    
    def parse_boolean(self) -> Dict:
        """Parse COSEM boolean"""
        if self.position >= len(self.data):
            raise ValueError("Unexpected end of data in boolean")
            
        value = self.data[self.position] != 0
        self.position += 1
        
        print(f"      ✅ Boolean: {value}")
        
        return {
            'type': 'boolean',
            'value': value
        }
    
    def parse_double_long(self) -> Dict:
        """Parse COSEM double-long (signed 32-bit)"""
        if self.position + 4 > len(self.data):
            raise ValueError("Unexpected end of data in double-long")
            
        value = int.from_bytes(self.data[self.position:self.position+4], 'big', signed=True)
        self.position += 4
        
        print(f"      🔢 Double-long (signed): {value}")
        
        # Check if this could be our target value
        if abs(value - 16384) < 100:
            print(f"      🎯 POTENTIAL MATCH for 16384: {value}")
        
        return {
            'type': 'double-long',
            'value': value
        }
    
    def parse_double_long_unsigned(self) -> Dict:
        """Parse COSEM double-long-unsigned (unsigned 32-bit)"""
        if self.position + 4 > len(self.data):
            raise ValueError("Unexpected end of data in double-long-unsigned")
            
        value = int.from_bytes(self.data[self.position:self.position+4], 'big', signed=False)
        self.position += 4
        
        print(f"      🔢 Double-long-unsigned: {value}")
        
        # Check if this could be our target value
        if abs(value - 16384) < 100:
            print(f"      🎯 POTENTIAL MATCH for 16384: {value}")
        
        return {
            'type': 'double-long-unsigned',
            'value': value
        }
    
    def parse_long(self) -> Dict:
        """Parse COSEM long (signed 16-bit)"""
        if self.position + 2 > len(self.data):
            raise ValueError("Unexpected end of data in long")
            
        value = int.from_bytes(self.data[self.position:self.position+2], 'big', signed=True)
        self.position += 2
        
        print(f"      🔢 Long (signed): {value}")
        
        # Check if this could be our target value
        if abs(value - 16384) < 100:
            print(f"      🎯 POTENTIAL MATCH for 16384: {value}")
        
        return {
            'type': 'long',
            'value': value
        }
    
    def parse_long_unsigned(self) -> Dict:
        """Parse COSEM long-unsigned (unsigned 16-bit)"""
        if self.position + 2 > len(self.data):
            raise ValueError("Unexpected end of data in long-unsigned")
            
        value = int.from_bytes(self.data[self.position:self.position+2], 'big', signed=False)
        self.position += 2
        
        print(f"      🔢 Long-unsigned: {value}")
        
        # Check if this could be our target value
        if abs(value - 16384) < 100:
            print(f"      🎯 POTENTIAL MATCH for 16384: {value}")
        
        return {
            'type': 'long-unsigned',
            'value': value
        }
    
    def parse_unsigned(self) -> Dict:
        """Parse COSEM unsigned (unsigned 8-bit)"""
        if self.position >= len(self.data):
            raise ValueError("Unexpected end of data in unsigned")
            
        value = self.data[self.position]
        self.position += 1
        
        print(f"      🔢 Unsigned: {value}")
        
        return {
            'type': 'unsigned',
            'value': value
        }
    
    def parse_octet_string(self) -> Dict:
        """Parse COSEM octet-string"""
        if self.position >= len(self.data):
            raise ValueError("Unexpected end of data in octet-string")
            
        length = self.data[self.position]
        self.position += 1
        
        if self.position + length > len(self.data):
            raise ValueError("Unexpected end of data in octet-string content")
            
        value = self.data[self.position:self.position+length]
        self.position += length
        
        print(f"      📝 Octet-string ({length} bytes): {value.hex()}")
        
        return {
            'type': 'octet-string',
            'length': length,
            'value': value
        }
    
    def parse_visible_string(self) -> Dict:
        """Parse COSEM visible-string"""
        if self.position >= len(self.data):
            raise ValueError("Unexpected end of data in visible-string")
            
        length = self.data[self.position]
        self.position += 1
        
        if self.position + length > len(self.data):
            raise ValueError("Unexpected end of data in visible-string content")
            
        value = self.data[self.position:self.position+length].decode('ascii', errors='ignore')
        self.position += length
        
        print(f"      📝 Visible-string: '{value}'")
        
        return {
            'type': 'visible-string',
            'length': length,
            'value': value
        }
    
    def parse_float32(self) -> Dict:
        """Parse COSEM float32"""
        if self.position + 4 > len(self.data):
            raise ValueError("Unexpected end of data in float32")
            
        import struct
        value = struct.unpack('>f', self.data[self.position:self.position+4])[0]
        self.position += 4
        
        print(f"      🔢 Float32: {value}")
        
        # Check if this could match our 0.12 target
        if abs(value - 0.12) < 0.01:
            print(f"      🎯 POTENTIAL MATCH for 0.12: {value}")
        
        return {
            'type': 'float32',
            'value': value
        }
    
    def parse_float64(self) -> Dict:
        """Parse COSEM float64"""
        if self.position + 8 > len(self.data):
            raise ValueError("Unexpected end of data in float64")
            
        import struct
        value = struct.unpack('>d', self.data[self.position:self.position+8])[0]
        self.position += 8
        
        print(f"      🔢 Float64: {value}")
        
        # Check if this could match our 0.12 target
        if abs(value - 0.12) < 0.01:
            print(f"      🎯 POTENTIAL MATCH for 0.12: {value}")
        
        return {
            'type': 'float64',
            'value': value
        }

def decrypt_and_parse_comprehensive(frame_hex: str) -> None:
    """Decrypt frame using Tom's algorithm and comprehensively parse COSEM data"""
    
    print(f"\n🔍 COMPREHENSIVE ANALYSIS: {frame_hex[:20]}...")
    print(f"Frame length: {len(frame_hex)//2} bytes")
    
    # Extract components
    frame_bytes = bytes.fromhex(frame_hex)
    security_control = frame_bytes[1]
    frame_counter = frame_bytes[2:6]
    ciphertext = frame_bytes[6:-2]  # Exclude FCS
    
    print(f"Security Control: 0x{security_control:02x}")
    print(f"Frame Counter: {frame_counter.hex()}")
    print(f"Ciphertext length: {len(ciphertext)} bytes")
    
    # Tom's algorithm parameters
    encryption_key = bytes.fromhex("5913F89BDEDBF557D3A2C85442856C98")
    system_title = b"ISKRAAM5"  # 8 bytes
    security_control_bytes = bytes([security_control])
    
    # Construct nonce: SystemTitle(8) + FrameCounter(4) + SecurityControl(1) + Padding(3)
    nonce = system_title + frame_counter + security_control_bytes + b'\x00\x00\x02'
    
    print(f"🧪 TOM'S ALGORITHM:")
    print(f"Nonce: {nonce.hex()}")
    
    # Create 128-bit counter starting from 1
    ctr = Counter.new(128, initial_value=1)
    cipher = AES.new(encryption_key, AES.MODE_CTR, counter=ctr)
    
    try:
        decrypted = cipher.decrypt(ciphertext)
        print(f"✅ Decrypted: {decrypted.hex()}")
        
        # Now do comprehensive COSEM parsing
        parser = COSEMParser()
        results = parser.parse_data(decrypted)
        
        print(f"\n📊 COSEM PARSING RESULTS:")
        print(f"Found {len(results)} top-level elements")
        
        # Look for specific values
        target_values_found = []
        
        def search_values(elements, path=""):
            for i, element in enumerate(elements):
                current_path = f"{path}[{i}]" if path else f"[{i}]"
                
                if isinstance(element, dict):
                    if 'value' in element:
                        value = element['value']
                        if isinstance(value, (int, float)):
                            if abs(value - 16384) < 100:
                                target_values_found.append(f"🎯 Found potential 16384 match: {value} at {current_path}")
                            elif abs(value - 0.12) < 0.01:
                                target_values_found.append(f"🎯 Found potential 0.12 match: {value} at {current_path}")
                    
                    if 'elements' in element:
                        search_values(element['elements'], current_path)
        
        search_values(results)
        
        if target_values_found:
            print(f"\n🎯 TARGET VALUE MATCHES:")
            for match in target_values_found:
                print(f"   {match}")
        else:
            print(f"\n❌ No target values (16384, 0.12) found in this frame")
            
        # Also try to find OBIS codes
        print(f"\n🔍 SEARCHING FOR OBIS PATTERNS:")
        hex_data = decrypted.hex()
        
        # Look for OBIS code patterns (1.8.0 = 01080000FF, 1.7.0 = 01070000FF)
        obis_180 = "01080000ff"  # 1.8.0
        obis_170 = "01070000ff"  # 1.7.0
        
        pos_180 = hex_data.find(obis_180)
        pos_170 = hex_data.find(obis_170)
        
        if pos_180 >= 0:
            print(f"   📍 Found OBIS 1.8.0 at hex position {pos_180}")
            # Try to extract value after OBIS code
            start = pos_180 + len(obis_180)
            if start < len(hex_data) - 8:  # Need at least 4 bytes for value
                value_hex = hex_data[start:start+8]
                try:
                    value = int(value_hex, 16)
                    print(f"      💡 Potential value after 1.8.0: {value}")
                except:
                    pass
                    
        if pos_170 >= 0:
            print(f"   📍 Found OBIS 1.7.0 at hex position {pos_170}")
            # Try to extract value after OBIS code
            start = pos_170 + len(obis_170)
            if start < len(hex_data) - 8:  # Need at least 4 bytes for value
                value_hex = hex_data[start:start+8]
                try:
                    value = int(value_hex, 16)
                    print(f"      💡 Potential value after 1.7.0: {value}")
                except:
                    pass
        
        if pos_180 < 0 and pos_170 < 0:
            print(f"   ❌ No OBIS codes 1.8.0 or 1.7.0 found")
            
    except Exception as e:
        print(f"❌ Decryption failed: {e}")

if __name__ == "__main__":
    # Test frames
    test_frames = [
        "96aa955737ab678a79a25a61dbd5b3ea67d2242b8627d2959b653af05440b345e3386cc5b04e5451a011b72038cf4492f5d304a2cd92caa58c932e2c",
        "96b220abe2e6f470b09c8a18a46d3da74ee745dfbbd24b845455132aba6133ca9328cc833ab7964b65b35ece721e882dc42d9cec3537d04cf9a15b",
        "96bae64d625626667b0cb676fbdacb45713f62236aa8f43966d6b62166b88da5925429f225e75bf26b330f0a71a0d4a34c6d3a214491236c1a79ab"
    ]
    
    print("🚀 COMPREHENSIVE COSEM ANALYSIS OF ISKRA AM550 FRAMES")
    print("=" * 70)
    
    for i, frame in enumerate(test_frames, 1):
        print(f"\n{'='*20} FRAME {i} {'='*20}")
        decrypt_and_parse_comprehensive(frame)