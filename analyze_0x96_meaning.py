#!/usr/bin/env python3

"""
Detailed analysis of 0x96 byte meaning in DLMS/COSEM context
"""

def analyze_0x96_meaning():
    """Analyze the meaning of 0x96 in DLMS/COSEM security context"""
    
    print("🔍 DETAILED ANALYSIS OF 0x96 BYTE")
    print("=" * 50)
    
    byte_value = 0x96
    print(f"Value: 0x{byte_value:02X} ({byte_value:3d} decimal)")
    
    # Binary representation
    binary = format(byte_value, '08b')
    print(f"Binary: {binary[:4]} {binary[4:]} (bits 7-0)")
    print()
    
    # Bit-by-bit analysis
    print("🔍 BIT-BY-BIT ANALYSIS:")
    print("Bit | Value | Meaning in DLMS/COSEM Context")
    print("-" * 45)
    
    for bit in range(7, -1, -1):
        bit_value = (byte_value >> bit) & 1
        meaning = get_dlms_bit_meaning(bit, bit_value)
        print(f" {bit}  |   {bit_value}   | {meaning}")
    
    print()
    
    # DLMS Security Control interpretation
    print("🔒 DLMS SECURITY CONTROL INTERPRETATION:")
    
    if 0x10 <= byte_value <= 0x3F:
        print("✅ Valid DLMS Security Control byte")
        
        # Security suite (bits 7-4)
        security_suite = (byte_value >> 4) & 0x0F
        print(f"Security Suite (bits 7-4): {security_suite} (0x{security_suite:X})")
        
        # Security policy (bits 3-0) 
        security_policy = byte_value & 0x0F
        print(f"Security Policy (bits 3-0): {security_policy} (0x{security_policy:X})")
        
        interpret_security_suite(security_suite)
        interpret_security_policy(security_policy)
        
    else:
        print("❌ Not a standard DLMS Security Control byte")
    
    # HDLC/MSB interpretation (your code's approach)
    print("\n📡 HDLC/MSB INTERPRETATION (Your Code's Approach):")
    
    msb_flag = (byte_value >> 7) & 1
    print(f"MSB flag (bit 7): {msb_flag}")
    
    if msb_flag == 1:
        print("🔄 Continuation frame (more data follows)")
    else:
        print("🏁 End frame (last frame in sequence)")
    
    # Check for encryption bit (common in DLMS)
    encryption_bit = (byte_value >> 4) & 1
    if encryption_bit:
        print("🔐 Encryption enabled (bit 4 = 1)")
    else:
        print("📝 No encryption (bit 4 = 0)")
    
    # Compare with your special patterns
    print("\n🎯 COMPARISON WITH YOUR SPECIAL PATTERNS:")
    print("Your code checks for:")
    print(f"  0x95 = Encrypted continuation data")
    print(f"  0x15 = End marker for encrypted data")
    print(f"  0x96 = {analyze_specific_pattern(0x96)}")
    
    # What 0x96 specifically means
    print(f"\n💡 WHAT 0x96 SPECIFICALLY MEANS:")
    print_0x96_interpretation()

def get_dlms_bit_meaning(bit_position, bit_value):
    """Get DLMS-specific meaning for each bit"""
    
    meanings = {
        7: {0: "End/Final frame", 1: "Continuation frame"},
        6: {0: "Reserved (0)", 1: "Reserved (1)"},
        5: {0: "Security suite bit 1=0", 1: "Security suite bit 1=1"},
        4: {0: "Security suite bit 0=0", 1: "Security suite bit 0=1"},
        3: {0: "Security policy bit 3=0", 1: "Security policy bit 3=1"},
        2: {0: "Security policy bit 2=0", 1: "Security policy bit 2=1"},
        1: {0: "Security policy bit 1=0", 1: "Security policy bit 1=1"},
        0: {0: "Security policy bit 0=0", 1: "Security policy bit 0=1"}
    }
    
    if bit_position in meanings and bit_value in meanings[bit_position]:
        return meanings[bit_position][bit_value]
    else:
        return "Unknown"

def interpret_security_suite(suite_value):
    """Interpret DLMS security suite value"""
    
    print(f"\n🛡️  Security Suite {suite_value} means:")
    
    suites = {
        0: "No security (plaintext)",
        1: "Authentication only", 
        2: "Encryption only",
        3: "Authentication + Encryption",
        9: "Suite 1 with digital signatures",
        10: "Suite 2 with digital signatures", 
        11: "Suite 3 with digital signatures"
    }
    
    if suite_value in suites:
        print(f"    {suites[suite_value]}")
        
        if suite_value == 9:  # 0x96 has suite 9
            print(f"    🔐 Uses AES-GCM-128 encryption")
            print(f"    ✍️  Includes digital signatures")
            print(f"    🔑 Requires authentication key")
            print(f"    🏷️  Uses authentication tags")
    else:
        print(f"    Unknown/Reserved security suite")

def interpret_security_policy(policy_value):
    """Interpret DLMS security policy value"""
    
    print(f"\n📋 Security Policy {policy_value} means:")
    
    # Security policy bits interpretation
    print(f"    Policy bits: {format(policy_value, '04b')}")
    
    # Common interpretations
    if policy_value == 6:  # 0x96 has policy 6
        print(f"    🔒 Encryption of APDU")
        print(f"    🛡️  Authentication of APDU")
        print(f"    📊 Integrity protection")
        print(f"    🚫 No broadcast allowed")

def analyze_specific_pattern(value):
    """Analyze specific pattern meaning"""
    
    if value == 0x96:
        return "Authenticated + Encrypted continuation frame (Suite 9, Policy 6)"
    elif value == 0x95:
        return "Authenticated + Encrypted continuation frame (Suite 9, Policy 5)"
    elif value == 0x15:
        return "Authentication only end frame (Suite 1, Policy 5)"
    else:
        return f"Unknown pattern (0x{value:02X})"

def print_0x96_interpretation():
    """Print comprehensive interpretation of 0x96"""
    
    print("0x96 = 10010110 binary")
    print()
    print("Bit 7 (1): CONTINUATION FRAME")
    print("  → This frame is part of a multi-frame sequence")
    print("  → More frames will follow")
    print()
    print("Bits 6-4 (001): SECURITY SUITE 1")
    print("  → Wait, let me recalculate...")
    
    # Correct calculation
    suite = (0x96 >> 4) & 0x0F
    policy = 0x96 & 0x0F
    
    print(f"Bits 7-4 ({format(suite, '04b')}): SECURITY SUITE {suite}")
    if suite == 9:
        print("  → Suite 9: Advanced security with digital signatures")
        print("  → Uses AES-GCM-128 encryption")
        print("  → Includes authentication tags")
    
    print(f"Bits 3-0 ({format(policy, '04b')}): SECURITY POLICY {policy}")
    if policy == 6:
        print("  → Policy 6: Full encryption + authentication")
        print("  → APDU is encrypted")
        print("  → APDU is authenticated")
        print("  → Integrity protected")
    
    print()
    print("🎯 SUMMARY FOR 0x96:")
    print("  This is a CONTINUATION frame (not the last)")
    print("  Using advanced security (Suite 9)")
    print("  With full encryption + authentication (Policy 6)")
    print("  Data is AES-GCM encrypted")
    print("  Includes authentication tag for integrity")

def compare_with_common_values():
    """Compare 0x96 with other common DLMS security values"""
    
    print("\n📊 COMPARISON WITH OTHER COMMON VALUES:")
    
    common_values = [
        (0x10, "Basic auth, end frame"),
        (0x11, "Basic auth, continuation frame"), 
        (0x30, "Full security, end frame"),
        (0x31, "Full security, continuation frame"),
        (0x90, "Advanced security, end frame"),
        (0x91, "Advanced security, continuation frame"),
        (0x95, "Your code's encrypted continuation"),
        (0x96, "Your actual frame value"),
        (0x15, "Your code's end marker")
    ]
    
    print("Value | Binary   | Suite | Policy | Cont | Description")
    print("-" * 65)
    
    for value, desc in common_values:
        binary = format(value, '08b')
        suite = (value >> 4) & 0x0F
        policy = value & 0x0F
        cont = "Yes" if (value >> 7) & 1 else "No"
        print(f"0x{value:02X}  | {binary} |   {suite}   |    {policy}   |  {cont}  | {desc}")

def main():
    analyze_0x96_meaning()
    compare_with_common_values()

if __name__ == "__main__":
    main()