
import hashlib, random, secrets

def default_hash(c=None):
    if isinstance(c, str):
        return hashlib.new("sha1", c.replace(' ', '').lower().encode()).hexdigest()
    return secrets.token_hex(32) + secrets.token_hex(16)
