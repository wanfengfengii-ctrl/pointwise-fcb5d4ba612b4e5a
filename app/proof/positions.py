SEGMENT_SEPARATOR = '\n'
SECTION_SEPARATOR = '\n\n'


def assemble_section_body(segments):
    return SEGMENT_SEPARATOR.join(segments)


def measure_positions(bodies):
    """Return half-open Unicode code point intervals in display order."""
    start = 0
    positions = []
    for body in bodies:
        end = start + len(body)
        positions.append((start, end))
        start = end + len(SECTION_SEPARATOR)
    return tuple(positions)
