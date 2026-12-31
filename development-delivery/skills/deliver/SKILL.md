---
name: deliver
description: Use only when the user explicitly requests the deliver shortcut for Development Delivery.
disable-model-invocation: true
---

# Deliver

Load `development-delivery:development-delivery` from this plugin through the host's skill loader, or the standalone `development-delivery` skill when installed that way. With local file access, the bundled workflow is [Development Delivery](../development-delivery/SKILL.md).

Apply that workflow to the current request, preserving task context and authorization. Resolve its references from its own skill directory. If already loaded, continue that workflow with the current candidate.

This entry contains no separate workflow. If the canonical skill cannot be loaded, report the missing dependency; do not claim its reviews or verification ran.
