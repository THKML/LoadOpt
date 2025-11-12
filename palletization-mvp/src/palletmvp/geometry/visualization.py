"""
Visualization tools for palletization debugging
Complete implementation from specification Section 6
"""
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import matplotlib.patches as patches
import numpy as np
from typing import Optional


def visualize_pallet(pallet, save_path: Optional[str] = None, show: bool = False):
    """
    Generate 4-subplot visualization for debugging
    MANDATORY: Call this for every test

    Args:
        pallet: Pallet object with placed_cases, dimensions, etc.
        save_path: Path to save figure (optional)
        show: Whether to display the plot (default False for tests)
    """
    fig = plt.figure(figsize=(16, 12))

    # Extract pallet properties
    deck_length = pallet.deck_length
    deck_width = pallet.deck_width
    max_height = pallet.max_height
    placed_cases = pallet.placed_cases

    # 1. Top view (X-Y plane)
    ax1 = fig.add_subplot(221)
    ax1.set_xlim(0, deck_length)
    ax1.set_ylim(0, deck_width)
    ax1.set_aspect('equal')
    ax1.set_title('Top View (X-Y)', fontsize=14, fontweight='bold')
    ax1.set_xlabel('X (length) [mm]')
    ax1.set_ylabel('Y (width) [mm]')
    ax1.grid(True, alpha=0.3)

    # Draw deck
    ax1.add_patch(patches.Rectangle(
        (0, 0), deck_length, deck_width,
        fill=False, edgecolor='blue', linewidth=2, label='Pallet deck'
    ))

    # Draw cases colored by layer
    colors = plt.cm.Set3(np.linspace(0, 1, 12))
    for case in placed_cases:
        layer_color = colors[case.layer_number % 12]
        ax1.add_patch(patches.Rectangle(
            (case.x, case.y),
            case.placed_length,
            case.placed_width,
            facecolor=layer_color,
            edgecolor='black',
            linewidth=1,
            alpha=0.7
        ))
        # Add SKU label
        ax1.text(
            case.x + case.placed_length/2,
            case.y + case.placed_width/2,
            case.sku[:8],  # Truncate long SKUs
            ha='center', va='center',
            fontsize=7, fontweight='bold'
        )

    # 2. Side view (X-Z plane)
    ax2 = fig.add_subplot(222)
    ax2.set_xlim(0, deck_length)
    ax2.set_ylim(0, max_height)
    ax2.set_aspect('equal')
    ax2.set_title('Side View (X-Z)', fontsize=14, fontweight='bold')
    ax2.set_xlabel('X (length) [mm]')
    ax2.set_ylabel('Z (height) [mm]')
    ax2.axhline(y=max_height, color='red', linestyle='--', linewidth=2, label='Max height')
    ax2.grid(True, alpha=0.3)

    # Color by weight
    if placed_cases:
        weights = [c.weight for c in placed_cases]
        norm = plt.Normalize(vmin=min(weights), vmax=max(weights))
        cmap = plt.cm.RdYlGn_r

        for case in placed_cases:
            ax2.add_patch(patches.Rectangle(
                (case.x, case.z),
                case.placed_length,
                case.placed_height,
                facecolor=cmap(norm(case.weight)),
                edgecolor='black',
                linewidth=1,
                alpha=0.7
            ))

    ax2.legend(loc='upper right')

    # 3. 3D view
    ax3 = fig.add_subplot(223, projection='3d')

    for case in placed_cases:
        x, y, z = case.x, case.y, case.z
        dx, dy, dz = case.placed_length, case.placed_width, case.placed_height

        # Define vertices of the box
        vertices = [
            [x, y, z], [x+dx, y, z], [x+dx, y+dy, z], [x, y+dy, z],
            [x, y, z+dz], [x+dx, y, z+dz], [x+dx, y+dy, z+dz], [x, y+dy, z+dz]
        ]

        # Define the 6 faces
        faces = [
            [vertices[j] for j in [0,1,5,4]],  # front
            [vertices[j] for j in [2,3,7,6]],  # back
            [vertices[j] for j in [0,3,7,4]],  # left
            [vertices[j] for j in [1,2,6,5]],  # right
            [vertices[j] for j in [0,1,2,3]],  # bottom
            [vertices[j] for j in [4,5,6,7]]   # top
        ]

        layer_color = colors[case.layer_number % 12]
        poly = Poly3DCollection(faces, alpha=0.6, edgecolor='black', linewidth=0.5)
        poly.set_facecolor(layer_color)
        ax3.add_collection3d(poly)

    ax3.set_xlim(0, deck_length)
    ax3.set_ylim(0, deck_width)
    ax3.set_zlim(0, max_height)
    ax3.set_xlabel('X (length)')
    ax3.set_ylabel('Y (width)')
    ax3.set_zlabel('Z (height)')
    ax3.set_title('3D View', fontsize=14, fontweight='bold')

    # 4. COG Analysis
    ax4 = fig.add_subplot(224)
    ax4.set_xlim(0, deck_length)
    ax4.set_ylim(0, deck_width)
    ax4.set_aspect('equal')
    ax4.set_title('COG Analysis', fontsize=14, fontweight='bold')
    ax4.set_xlabel('X (length) [mm]')
    ax4.set_ylabel('Y (width) [mm]')

    # Deck
    ax4.add_patch(patches.Rectangle(
        (0, 0), deck_length, deck_width,
        fill=True, facecolor='lightblue', alpha=0.2, edgecolor='blue', linewidth=2
    ))

    # COG tolerance zone
    center_x, center_y = deck_length/2, deck_width/2
    cog_tolerance_x = pallet.cog_tolerance_x
    cog_tolerance_y = pallet.cog_tolerance_y

    ax4.add_patch(patches.Rectangle(
        (center_x - cog_tolerance_x, center_y - cog_tolerance_y),
        2*cog_tolerance_x,
        2*cog_tolerance_y,
        fill=True, facecolor='lightgreen', alpha=0.3,
        edgecolor='green', linewidth=2,
        label='COG tolerance'
    ))

    # Calculate COG
    cog = calculate_cog(placed_cases)

    # Plot COG
    ax4.plot(cog['x'], cog['y'], 'ro', markersize=15,
             label=f'COG ({cog["x"]:.0f}, {cog["y"]:.0f})', zorder=10)
    ax4.plot(center_x, center_y, 'bx', markersize=15, markeredgewidth=3,
             label='Center', zorder=10)
    ax4.plot([center_x, cog['x']], [center_y, cog['y']],
             'r--', linewidth=2, alpha=0.5)

    # Check violation
    violation_x = abs(cog['x'] - center_x) - cog_tolerance_x
    violation_y = abs(cog['y'] - center_y) - cog_tolerance_y

    if violation_x > 0 or violation_y > 0:
        ax4.text(center_x, deck_width*0.9,
                f'⚠️ COG VIOLATION: {max(violation_x, violation_y):.1f}mm',
                ha='center', fontsize=12, color='red', fontweight='bold',
                bbox=dict(boxstyle='round', facecolor='yellow', alpha=0.8))
    else:
        ax4.text(center_x, deck_width*0.9,
                '✓ COG within tolerance',
                ha='center', fontsize=12, color='green', fontweight='bold',
                bbox=dict(boxstyle='round', facecolor='lightgreen', alpha=0.8))

    ax4.legend(loc='upper left')
    ax4.grid(True, alpha=0.3)

    # Overall title
    total_weight = sum(c.weight for c in placed_cases)
    plt.suptitle(
        f'Pallet {pallet.pallet_id} - {len(placed_cases)} cases, {total_weight:.1f}kg',
        fontsize=16, fontweight='bold'
    )
    plt.tight_layout()

    if save_path:
        plt.savefig(save_path, dpi=150, bbox_inches='tight')
        print(f"✓ Visualization saved to {save_path}")

    if show:
        plt.show()
    else:
        plt.close()


def calculate_cog(placed_cases):
    """
    Calculate 3D center of gravity

    Args:
        placed_cases: List of placed case objects

    Returns:
        dict with x, y, z coordinates
    """
    if not placed_cases:
        return {"x": 0, "y": 0, "z": 0}

    total_weight = sum(c.weight for c in placed_cases)

    if total_weight == 0:
        return {"x": 0, "y": 0, "z": 0}

    cog_x = sum((c.x + c.placed_length/2) * c.weight for c in placed_cases) / total_weight
    cog_y = sum((c.y + c.placed_width/2) * c.weight for c in placed_cases) / total_weight
    cog_z = sum((c.z + c.placed_height/2) * c.weight for c in placed_cases) / total_weight

    return {"x": cog_x, "y": cog_y, "z": cog_z}


def visualize_skyline(skyline, placed_cases=None, save_path: Optional[str] = None):
    """
    Visualize skyline state for debugging

    Args:
        skyline: Skyline object
        placed_cases: Optional list of placed cases to show
        save_path: Path to save figure
    """
    fig, ax = plt.subplots(figsize=(12, 8))

    ax.set_xlim(0, skyline.deck_length)
    ax.set_ylim(0, skyline.deck_width)
    ax.set_aspect('equal')
    ax.set_title('Skyline State', fontsize=14, fontweight='bold')
    ax.set_xlabel('X (length) [mm]')
    ax.set_ylabel('Y (width) [mm]')
    ax.grid(True, alpha=0.3)

    # Draw placed cases
    if placed_cases:
        for case in placed_cases:
            ax.add_patch(patches.Rectangle(
                (case.x, case.y),
                case.placed_length,
                case.placed_width,
                facecolor='lightblue',
                edgecolor='black',
                linewidth=1,
                alpha=0.5
            ))

    # Draw skyline segments
    for segment in skyline.segments:
        ax.plot([segment.x, segment.x + segment.width],
                [segment.y, segment.y],
                'r-', linewidth=3, label='Skyline' if segment == skyline.segments[0] else '')
        ax.plot([segment.x, segment.x],
                [0, segment.y],
                'r--', linewidth=1, alpha=0.5)

    ax.legend()

    if save_path:
        plt.savefig(save_path, dpi=150, bbox_inches='tight')
        plt.close()
    else:
        plt.show()
