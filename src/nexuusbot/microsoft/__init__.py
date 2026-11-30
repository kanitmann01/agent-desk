"""The connected Microsoft account: Graph collectors and the sign-in.

Kanit reversed the "no Graph, no sign-in" decision on 2026-11-29: the
desk signs in once with the user's own work account and reads the
calendar and mail headers itself, so nobody builds a Power Automate
flow or saves .eml files. Everything here plugs into the existing
feeder contracts; the feeder package itself still imports no network
client.
"""
