#!/usr/bin/env python3
"""
Utility to easily add new frames to the Iskra AM550 test cases.
"""

from app.energy_agent.smart_meter_reader.dhlc_blocks import SmartMeterPayloadExtractor
import sys

def add_frame_from_log_file(log_file_path, start_line=0, max_frames=None):
    """
    Add frames from a log file to the test cases.
    """
    
    print(f"📄 Reading frames from: {log_file_path}")
    
    try:
        with open(log_file_path, 'r') as f:
            lines = [line.strip() for line in f.readlines() if line.strip()]
        
        print(f"📏 Found {len(lines)} total lines")
        
        extractor = SmartMeterPayloadExtractor()
        frames_added = 0
        
        for i, hex_frame in enumerate(lines[start_line:], start_line + 1):
            if max_frames and frames_added >= max_frames:
                break
                
            if not (hex_frame.startswith('7e') and hex_frame.endswith('ff')):
                continue
            
            print(f"\n🔍 Processing line {i}: {len(hex_frame)} characters")
            
            try:
                # Extract payload
                blocks = extractor.process_hex_payload(hex_frame)
                
                if len(blocks) > 0:
                    payload_data = blocks[0]['payload_data']
                    
                    if len(payload_data) >= 5:
                        frame_counter = payload_data[1:5].hex()
                        
                        # Generate frame entry
                        frame_entry = {
                            "name": f"Frame {frames_added + 4} - {frame_counter.upper()}",  # Start from Frame 4
                            "hdlc_frame": hex_frame,
                            "expected_payload": payload_data.hex(),
                            "frame_counter": frame_counter,
                            "description": f"Frame from log line {i} with counter {int.from_bytes(payload_data[1:5], 'big')}"
                        }
                        
                        print(f"   ✅ Generated frame entry:")
                        print("        {")
                        print(f'            "name": "{frame_entry["name"]}",')
                        print(f'            "hdlc_frame": "{frame_entry["hdlc_frame"]}",')
                        print(f'            "expected_payload": "{frame_entry["expected_payload"]}",')
                        print(f'            "frame_counter": "{frame_entry["frame_counter"]}",')
                        print(f'            "description": "{frame_entry["description"]}"')
                        print("        },")
                        
                        frames_added += 1
                    else:
                        print(f"   ❌ Payload too short: {len(payload_data)} bytes")
                else:
                    print(f"   ❌ No payload extracted")
                    
            except Exception as e:
                print(f"   ❌ Error processing frame: {str(e)[:50]}...")
        
        print(f"\n🎯 Generated {frames_added} frame entries")
        print(f"\n💡 Copy the frame entries above and add them to TEST_FRAMES in test_iskra_ctr.py")
        
    except FileNotFoundError:
        print(f"❌ File not found: {log_file_path}")
    except Exception as e:
        print(f"❌ Error: {e}")

def add_single_frame(hex_frame, name=None, description=""):
    """
    Add a single frame to test cases.
    """
    
    if not name:
        name = f"Custom Frame - {hex_frame[:8].upper()}"
    
    print(f"🔍 Processing custom frame: {name}")
    
    try:
        extractor = SmartMeterPayloadExtractor()
        blocks = extractor.process_hex_payload(hex_frame)
        
        if len(blocks) > 0:
            payload_data = blocks[0]['payload_data']
            
            if len(payload_data) >= 5:
                frame_counter = payload_data[1:5].hex()
                frame_counter_int = int.from_bytes(payload_data[1:5], 'big')
                
                frame_entry = {
                    "name": name,
                    "hdlc_frame": hex_frame,
                    "expected_payload": payload_data.hex(),
                    "frame_counter": frame_counter,
                    "description": description or f"Custom frame with counter {frame_counter_int}"
                }
                
                print(f"✅ Frame entry generated:")
                print("    {")
                print(f'        "name": "{frame_entry["name"]}",')
                print(f'        "hdlc_frame": "{frame_entry["hdlc_frame"]}",')
                print(f'        "expected_payload": "{frame_entry["expected_payload"]}",')
                print(f'        "frame_counter": "{frame_entry["frame_counter"]}",')
                print(f'        "description": "{frame_entry["description"]}"')
                print("    },")
                
                return frame_entry
            else:
                print(f"❌ Payload too short: {len(payload_data)} bytes")
        else:
            print(f"❌ No payload extracted from frame")
            
    except Exception as e:
        print(f"❌ Error processing frame: {e}")
    
    return None

if __name__ == "__main__":
    print("="*80)
    print("🔧 ISKRA AM550 FRAME ADDITION UTILITY")
    print("="*80)
    
    if len(sys.argv) < 2:
        print("Usage:")
        print("  Add frames from log file:")
        print("    python add_test_frames.py /path/to/logfile.log [start_line] [max_frames]")
        print("")
        print("  Add single frame:")
        print("    python add_test_frames.py 'hex_frame_data' 'Frame Name' 'Description'")
        print("")
        print("Examples:")
        print("  python add_test_frames.py tomsframes.log 0 5")
        print("  python add_test_frames.py '7e3b3d...' 'My Frame' 'Test frame'")
        sys.exit(1)
    
    first_arg = sys.argv[1]
    
    # Check if it's a hex frame (starts with 7e) or file path
    if first_arg.startswith('7e') and len(first_arg) > 20:
        # Single frame mode
        name = sys.argv[2] if len(sys.argv) > 2 else None
        description = sys.argv[3] if len(sys.argv) > 3 else ""
        add_single_frame(first_arg, name, description)
    else:
        # Log file mode
        log_file = first_arg
        start_line = int(sys.argv[2]) if len(sys.argv) > 2 else 0
        max_frames = int(sys.argv[3]) if len(sys.argv) > 3 else None
        add_frame_from_log_file(log_file, start_line, max_frames)