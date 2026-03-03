# -*- coding: utf-8 -*-
"""Simple in-process event bus for SSE notifications.

Usage:
    from copaw.app.events import publish_event
    publish_event({"type": "task_completed", "title": "...", "body": "..."})

Events are delivered to all SSE subscribers via the arena router's /events endpoint.
"""
from copaw.app.routers.arena import publish_event

__all__ = ["publish_event"]
