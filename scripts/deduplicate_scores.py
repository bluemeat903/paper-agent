#!/usr/bin/env python3
"""
Post-processing script to enforce De-Tie (score uniqueness) across all papers.
Applies the v4 priority ordering from the GLM prompt.
"""

import json
import sys
from typing import Dict, List, Tuple
from collections import Counter

def get_priority_key(filename: str, detail: Dict) -> Tuple:
    """
    Priority ordering for De-Tie (from v4 prompt):
    1. 是否锚点 (anchor status)
    2. PD/MT 的胜负与 margin
    3. B_total (证据)
    4. A_total (体系)
    5. C_total (落地)
    6. experiments_score
    7. writing_score
    8. has_real_deploy_or_user_study / reports_budget_latency signals
    9. id (filename)
    """
    systems = detail.get('systems', {})

    # Check if paper is anchor (recommendation == "推荐" with high confidence)
    is_anchor = (
        detail.get('recommendation') == '推荐' and
        detail.get('confidence') in ['high', 'very_high']
    )

    # Get system scores
    B_total = systems.get('B_total', 0)
    A_total = systems.get('A_total', 0)
    C_total = systems.get('C_total', 0)

    # Get dimension scores
    experiments = detail.get('experiments_score', 0)
    writing = detail.get('writing_score', 0)

    # Note: PD/MT margin not available in single-batch scoring
    # We use negative values so higher scores sort first
    return (
        1 if is_anchor else 0,  # Anchors first
        -B_total,
        -A_total,
        -C_total,
        -experiments,
        -writing,
        filename  # Lexicographic tie-breaker
    )

def deduplicate_scores(input_file: str, output_file: str, clip_max: int = 96) -> None:
    """
    Enforce De-Tie: ensure all scores are unique by applying micro-adjustments.

    Args:
        input_file: Path to input JSON with potential duplicates
        output_file: Path to output JSON with unique scores
        clip_max: Maximum allowed score (default 96 from v4 prompt)
    """

    # Load data
    with open(input_file, 'r', encoding='utf-8') as f:
        data = json.load(f)

    print(f"📥 Loaded {len(data)} papers from {input_file}")

    # Step 1: Clip scores exceeding max
    clipped_count = 0
    for filename, content in data.items():
        if content['score'] > clip_max:
            old_score = content['score']
            content['score'] = clip_max
            content['detail']['total_score'] = clip_max
            content['detail']['systems']['calibrated'] = clip_max

            # Add note to weaknesses
            if '上限裁剪' not in content['detail'].get('weaknesses', []):
                content['detail'].setdefault('weaknesses', []).append('上限裁剪')

            clipped_count += 1
            print(f"  ✂️ Clipped {filename}: {old_score} → {clip_max}")

    if clipped_count > 0:
        print(f"✓ Clipped {clipped_count} papers to max={clip_max}")

    # Step 2: Detect duplicates
    scores = [v['score'] for v in data.values()]
    score_counts = Counter(scores)
    duplicates = {s: c for s, c in score_counts.items() if c > 1}

    if not duplicates:
        print("✓ No duplicates found, all scores are unique!")
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return

    print(f"\n⚠️  Found {len(duplicates)} duplicate score values:")
    for score, count in sorted(duplicates.items(), key=lambda x: -x[1]):
        print(f"  Score {score}: {count} papers")

    # Step 3: Apply De-Tie using priority ordering with balanced adjustments
    print(f"\n🔧 Applying De-Tie mechanism...")

    # Create a global ranking of all papers by priority
    all_papers = [(filename, content, content['score'])
                  for filename, content in data.items()]

    # Sort by: original_score DESC, then priority
    all_papers.sort(key=lambda x: (-x[2], get_priority_key(x[0], x[1]['detail'])))

    # Assign unique scores preserving relative order
    # Strategy: For each duplicate group, alternate up/down to maintain average
    used_scores = set()
    adjustments = []

    # Track which direction to try first (alternates for each collision)
    alternate_up = False

    for filename, content, original_score in all_papers:
        # Try to keep original score if possible
        if original_score not in used_scores:
            new_score = original_score
            used_scores.add(new_score)
        else:
            # Original score is taken, try nearby scores
            # Alternate between going up and down to balance distribution
            if alternate_up:
                # Try up first, then down
                new_score = original_score + 1
                while new_score in used_scores and new_score <= clip_max:
                    new_score += 1

                if new_score > clip_max or new_score in used_scores:
                    # Fallback to going down
                    new_score = original_score - 1
                    while new_score in used_scores and new_score > 0:
                        new_score -= 1
            else:
                # Try down first, then up
                new_score = original_score - 1
                while new_score in used_scores and new_score > 0:
                    new_score -= 1

                if new_score < 0 or new_score in used_scores:
                    # Fallback to going up
                    new_score = original_score + 1
                    while new_score in used_scores and new_score <= clip_max:
                        new_score += 1

            used_scores.add(new_score)
            alternate_up = not alternate_up  # Alternate for next collision

        if new_score != original_score:
            content['score'] = new_score
            content['detail']['total_score'] = new_score
            content['detail']['systems']['calibrated'] = new_score

            adjustments.append((filename, original_score, new_score))
            print(f"  📊 {filename}: {original_score} → {new_score}")

    print(f"\n✓ Applied {len(adjustments)} micro-adjustments")

    # Step 4: Verify uniqueness
    final_scores = [v['score'] for v in data.values()]
    final_unique = len(set(final_scores))

    if final_unique != len(final_scores):
        print(f"❌ ERROR: Still have duplicates! Unique: {final_unique}, Total: {len(final_scores)}")
        sys.exit(1)

    print(f"✅ All scores are now unique! ({final_unique} papers)")

    # Step 5: Print final statistics
    print(f"\n📊 Final statistics:")
    print(f"  Total papers: {len(final_scores)}")
    print(f"  Score range: {min(final_scores)}-{max(final_scores)}")
    print(f"  Average: {sum(final_scores)/len(final_scores):.1f}")
    print(f"  Papers ≥95: {sum(1 for s in final_scores if s >= 95)} ({sum(1 for s in final_scores if s >= 95)/len(final_scores)*100:.1f}%)")
    print(f"  Papers at 100: {sum(1 for s in final_scores if s == 100)}")

    # Check v4 constraints
    compliant = True
    if max(final_scores) > clip_max:
        print(f"  ❌ Top-1 = {max(final_scores)} (should be ≤{clip_max})")
        compliant = False
    if sum(1 for s in final_scores if s == 100) > 0:
        print(f"  ❌ Has papers at 100 (prohibited)")
        compliant = False
    if sum(1 for s in final_scores if s >= 95) / len(final_scores) > 0.15:
        print(f"  ⚠️  ≥95 ratio = {sum(1 for s in final_scores if s >= 95)/len(final_scores)*100:.1f}% (should be ≤15%)")

    if compliant:
        print("  ✅ All v4 constraints satisfied!")

    # Save results
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"\n💾 Saved to {output_file}")

if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description='Enforce De-Tie on paper scores')
    parser.add_argument('--input', required=True, help='Input JSON file')
    parser.add_argument('--output', required=True, help='Output JSON file')
    parser.add_argument('--clip-max', type=int, default=96, help='Maximum score (default: 96)')

    args = parser.parse_args()

    deduplicate_scores(args.input, args.output, args.clip_max)
