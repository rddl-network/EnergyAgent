import time
from app.RddlInteraction.rddl.signing import getHash
from app.RddlInteraction.TrustWallet.TrustWalletConnector import TrustWalletConnector
import binascii


# trust_wallet = TrustWalletConnector("/dev/tty.usbmodem1101")
trust_wallet = TrustWalletConnector(port_name="/dev/ttyACM0", timeout=600000)


slot = 2
# wrappedPubKey = trust_wallet.create_SE050_keypair_secp256k1(slot)

keys = trust_wallet.get_planetmint_keys()

print("Wrapped Pubkey: " + keys['pubkey'])
time.sleep(0.2)
