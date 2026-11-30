"""Capability gates sourced from bundled profile manifests."""
from .native_profiles import canonical_profile
from .profile_registry import MANIFESTS

def capabilities(profile):
    return dict(MANIFESTS[canonical_profile(profile)]["capabilities"])

def require(profile,operation):
    if not capabilities(profile).get(operation,False):
        raise ValueError(f"{operation} unavailable for {profile}")
