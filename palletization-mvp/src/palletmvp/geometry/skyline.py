"""
Skyline Algorithm for 2D Bin Packing
Complete working implementation from specification Section 4.1
"""
from typing import List, Tuple, Optional
from dataclasses import dataclass


@dataclass
class SkylineSegment:
    """Segment of the skyline at a specific height"""
    x: float  # X-coordinate where segment starts
    y: float  # Y-coordinate (height) of this segment
    width: float  # Width of this segment in X direction


class Skyline:
    """
    Skyline data structure for 2D bin packing
    Tracks the "horizon" of placed rectangles

    Coordinate system:
    - X-axis: length (0 to deck_length)
    - Y-axis: width (0 to deck_width)
    - Origin (0,0) at front-left corner
    """

    def __init__(self, deck_length: float, deck_width: float):
        self.deck_length = deck_length
        self.deck_width = deck_width
        # Initially: one segment covering full width at Y=0
        self.segments: List[SkylineSegment] = [
            SkylineSegment(x=0, y=0, width=deck_width)
        ]

    def find_position(self, case_length: float, case_width: float) -> Optional[Tuple[float, float]]:
        """
        Find a position where case can be placed

        Args:
            case_length: Length of case (X dimension)
            case_width: Width of case (Y dimension)

        Returns:
            (x, y) if found, None otherwise

        Strategy: First-fit (try segments in order)
        """
        for segment in self.segments:
            x, y = segment.x, segment.y

            # Check if case fits
            if x + case_length > self.deck_length:
                continue
            if y + case_width > self.deck_width:
                continue

            return (x, y)

        return None

    def place_case(self, x: float, y: float, case_length: float, case_width: float):
        """
        Update skyline after placing a case

        This is the complete, working implementation that handles:
        - Segment splitting when case overlaps
        - New segment creation on top of case
        - Segment merging for adjacent segments at same height

        Args:
            x: X position of case
            y: Y position of case
            case_length: Length of case (X dimension)
            case_width: Width of case (Y dimension)
        """
        new_segments = []
        case_right = x + case_length
        case_top = y + case_width

        for segment in self.segments:
            seg_left = segment.x
            seg_right = segment.x + segment.width

            # Case 1: Segment completely to the left of case
            if seg_right <= x:
                new_segments.append(segment)
                continue

            # Case 2: Segment completely to the right of case
            if seg_left >= case_right:
                new_segments.append(segment)
                continue

            # Case 3: Segment overlaps with case - need to split

            # Left portion (before case)
            if seg_left < x:
                left_width = x - seg_left
                new_segments.append(
                    SkylineSegment(x=seg_left, y=segment.y, width=left_width)
                )

            # Right portion (after case)
            if seg_right > case_right:
                right_width = seg_right - case_right
                new_segments.append(
                    SkylineSegment(x=case_right, y=segment.y, width=right_width)
                )

        # Add new segment on top of placed case
        new_segments.append(
            SkylineSegment(x=x, y=case_top, width=case_length)
        )

        # Sort by x-coordinate
        new_segments.sort(key=lambda s: s.x)

        # Merge adjacent segments at same height
        self.segments = self._merge_segments(new_segments)

    def _merge_segments(self, segments: List[SkylineSegment]) -> List[SkylineSegment]:
        """
        Merge adjacent segments at same height

        Args:
            segments: List of segments sorted by x-coordinate

        Returns:
            Merged list of segments
        """
        if not segments:
            return []

        merged = [segments[0]]

        for seg in segments[1:]:
            last = merged[-1]

            # Check if adjacent and same height
            if abs(last.x + last.width - seg.x) < 0.001 and abs(last.y - seg.y) < 0.001:
                # Merge: extend last segment's width
                merged[-1] = SkylineSegment(
                    x=last.x,
                    y=last.y,
                    width=last.width + seg.width
                )
            else:
                merged.append(seg)

        return merged

    def get_segments_sorted(self) -> List[SkylineSegment]:
        """
        Return segments sorted by (y, x) for deterministic placement

        Returns:
            Sorted list of segments (lowest Y first, then lowest X)
        """
        return sorted(self.segments, key=lambda s: (s.y, s.x))

    def get_state(self) -> dict:
        """
        Get current state for debugging

        Returns:
            Dictionary with skyline state
        """
        return {
            "deck_length": self.deck_length,
            "deck_width": self.deck_width,
            "num_segments": len(self.segments),
            "segments": [
                {"x": s.x, "y": s.y, "width": s.width}
                for s in self.segments
            ]
        }
