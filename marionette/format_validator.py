#!/usr/bin/env python3
# coding: utf-8
"""
Format validation utilities for Marionette formats.

Validates format structure including:
- Graph structure (path from start to end state)
- Probability distributions (probabilities sum to 1)
"""


class FormatValidationError(Exception):
    """Exception raised when format validation fails."""
    pass


def validate_format(parsed_format):
    """
    Validate a parsed Marionette format.
    
    Args:
        parsed_format: MarionetteFormat object returned by parse()
        
    Raises:
        FormatValidationError: If validation fails
    """
    transitions = parsed_format.get_transitions()
    
    if not transitions:
        raise FormatValidationError("Format has no transitions")
    
    # Group transitions by source state
    transitions_by_src = {}
    states = set()
    
    for transition in transitions:
        src = transition.get_src()
        dst = transition.get_dst()
        states.add(src)
        states.add(dst)
        
        if src not in transitions_by_src:
            transitions_by_src[src] = []
        transitions_by_src[src].append(transition)
    
    # Validate that start state exists
    if 'start' not in states:
        raise FormatValidationError("Format must have a 'start' state")
    
    # Validate probability distributions for each source state
    for src_state, state_transitions in transitions_by_src.items():
        # Skip error transitions when calculating probability sums
        prob_sum = 0.0
        has_error = False
        
        for transition in state_transitions:
            if transition.is_error_transition():
                has_error = True
            else:
                prob = transition.get_probability()
                if prob < 0.0 or prob > 1.0:
                    raise FormatValidationError(
                        f"Transition from '{src_state}' to '{transition.get_dst()}' "
                        f"has invalid probability {prob} (must be between 0.0 and 1.0)")
                prob_sum += prob
        
        # Probabilities should sum to 1.0 (within floating point tolerance)
        # Allow some tolerance for floating point arithmetic
        if not has_error and abs(prob_sum - 1.0) > 0.001:
            raise FormatValidationError(
                f"Transitions from state '{src_state}' have probabilities summing to "
                f"{prob_sum:.6f} (must sum to 1.0)")

    # Formats without an end state may loop indefinitely.
    if 'end' in states and not _has_path(transitions_by_src, 'start', 'end'):
        raise FormatValidationError(
            "No path exists from 'start' state to 'end' state")


def _has_path(transitions_by_src, start, end):
    """Check reachability without relying on Python's recursion limit."""
    visited = {start}
    pending = [start]
    while pending:
        state = pending.pop()
        if state == end:
            return True
        for transition in transitions_by_src.get(state, ()):
            dst = transition.get_dst()
            if dst not in visited:
                visited.add(dst)
                pending.append(dst)
    return False
