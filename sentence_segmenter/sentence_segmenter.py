import re
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
import os
import sys

try:
    from .rule_manager import RuleManager, SentenceRule, RuleType
except ImportError:
    sys.path.insert(0, os.path.dirname(__file__))
    from rule_manager import RuleManager, SentenceRule, RuleType


@dataclass
class SegmentResult:
    text: str
    start_pos: int
    end_pos: int
    triggered_rules: List[Dict]


@dataclass
class SentenceSegmentResult:
    original_text: str
    processed_text: str
    segments: List[SegmentResult]
    all_triggered_rules: List[Dict]


class SentenceSegmenter:
    def __init__(
        self,
        rule_manager: Optional[RuleManager] = None,
        use_punc_model: bool = False,
        punc_model_dir: Optional[str] = None
    ):
        if rule_manager is None:
            rule_manager = RuleManager()
        self.rule_manager = rule_manager
        self.use_punc_model = use_punc_model
        self.punc_model = None
        
        if use_punc_model:
            self._init_punc_model(punc_model_dir)

    def _init_punc_model(self, punc_model_dir: Optional[str] = None):
        try:
            wenet_path = os.path.join(os.path.dirname(__file__), '..')
            if wenet_path not in sys.path:
                sys.path.insert(0, wenet_path)
            
            from wenet.cli.punc_model import load_model as load_punc_model
            self.punc_model = load_punc_model(punc_model_dir)
        except Exception as e:
            print(f"Warning: Failed to load punctuation model: {e}")
            print("Will use rule-based segmentation only.")
            self.punc_model = None

    def add_punctuation(self, text: str) -> str:
        if self.punc_model is not None:
            return self.punc_model(text)
        return text

    def _find_all_matches(self, text: str, rules: List[SentenceRule]) -> List[Tuple[int, int, SentenceRule]]:
        matches = []
        
        for rule in rules:
            if rule.rule_type == RuleType.REGEX:
                try:
                    pattern = re.compile(rule.pattern)
                    for match in pattern.finditer(text):
                        start = match.start()
                        end = match.end()
                        matches.append((start, end, rule))
                except re.error:
                    continue
            else:
                pattern = rule.pattern
                start_idx = 0
                while True:
                    pos = text.find(pattern, start_idx)
                    if pos == -1:
                        break
                    end_pos = pos + len(pattern)
                    matches.append((pos, end_pos, rule))
                    start_idx = end_pos
        
        matches.sort(key=lambda x: (x[0], x[2].priority))
        return matches

    def _merge_overlapping_matches(
        self,
        matches: List[Tuple[int, int, SentenceRule]]
    ) -> List[Tuple[int, int, List[SentenceRule]]]:
        if not matches:
            return []
        
        merged = []
        current_start, current_end, current_rules = matches[0][0], matches[0][1], [matches[0][2]]
        
        for start, end, rule in matches[1:]:
            if start < current_end:
                if end > current_end:
                    current_end = end
                if rule not in current_rules:
                    current_rules.append(rule)
            else:
                merged.append((current_start, current_end, current_rules))
                current_start, current_end, current_rules = start, end, [rule]
        
        merged.append((current_start, current_end, current_rules))
        return merged

    def segment(
        self,
        text: str,
        use_punctuation: bool = True
    ) -> SentenceSegmentResult:
        processed_text = text
        if use_punctuation and self.punc_model is not None:
            processed_text = self.add_punctuation(text)
        
        enabled_rules = self.rule_manager.get_enabled_rules()
        
        matches = self._find_all_matches(processed_text, enabled_rules)
        merged_matches = self._merge_overlapping_matches(matches)
        
        segments = []
        all_triggered_rules = []
        last_end = 0
        
        for start, end, rules in merged_matches:
            break_position = rules[0].break_position
            for r in rules:
                if r.priority < rules[0].priority:
                    break_position = r.break_position
            
            if break_position == "before":
                break_point = start
            elif break_position == "after":
                break_point = end
            else:
                break_point = end
            
            if break_point > last_end and last_end < len(processed_text):
                segment_text = processed_text[last_end:break_point].strip()
                if segment_text:
                    triggered_info = []
                    for r in rules:
                        rule_info = {
                            "rule_id": r.id,
                            "rule_name": r.name,
                            "rule_type": r.rule_type.value,
                            "pattern": r.pattern,
                            "match_start": start,
                            "match_end": end,
                            "matched_text": processed_text[start:end]
                        }
                        triggered_info.append(rule_info)
                        all_triggered_rules.append(rule_info)
                    
                    segment = SegmentResult(
                        text=segment_text,
                        start_pos=last_end,
                        end_pos=break_point,
                        triggered_rules=triggered_info
                    )
                    segments.append(segment)
                last_end = break_point
        
        if last_end < len(processed_text):
            remaining_text = processed_text[last_end:].strip()
            if remaining_text:
                segment = SegmentResult(
                    text=remaining_text,
                    start_pos=last_end,
                    end_pos=len(processed_text),
                    triggered_rules=[]
                )
                segments.append(segment)
        
        return SentenceSegmentResult(
            original_text=text,
            processed_text=processed_text,
            segments=segments,
            all_triggered_rules=all_triggered_rules
        )

    def segment_to_dict(self, text: str, use_punctuation: bool = True) -> Dict:
        result = self.segment(text, use_punctuation)
        return {
            "original_text": result.original_text,
            "processed_text": result.processed_text,
            "segments": [
                {
                    "text": s.text,
                    "start_pos": s.start_pos,
                    "end_pos": s.end_pos,
                    "triggered_rules": s.triggered_rules
                }
                for s in result.segments
            ],
            "all_triggered_rules": result.all_triggered_rules,
            "segment_count": len(result.segments)
        }
