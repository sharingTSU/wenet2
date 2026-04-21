import json
import os
from typing import List, Dict, Optional
from dataclasses import dataclass, asdict
from enum import Enum
from datetime import datetime


class RuleType(str, Enum):
    KEYWORD = "keyword"
    PUNCTUATION = "punctuation"
    MOOD_WORD = "mood_word"
    REGEX = "regex"
    LENGTH = "length"


@dataclass
class SentenceRule:
    id: int
    name: str
    rule_type: RuleType
    pattern: str
    description: str
    enabled: bool
    priority: int
    break_position: str
    created_at: str
    updated_at: str

    def to_dict(self) -> Dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict) -> 'SentenceRule':
        if 'rule_type' in data:
            data['rule_type'] = RuleType(data['rule_type'])
        return cls(**data)


DEFAULT_RULES = [
    {
        "name": "句号断句",
        "rule_type": RuleType.PUNCTUATION,
        "pattern": "。",
        "description": "遇到句号时断句",
        "enabled": True,
        "priority": 1,
        "break_position": "after"
    },
    {
        "name": "问号断句",
        "rule_type": RuleType.PUNCTUATION,
        "pattern": "？",
        "description": "遇到问号时断句",
        "enabled": True,
        "priority": 1,
        "break_position": "after"
    },
    {
        "name": "感叹号断句",
        "rule_type": RuleType.PUNCTUATION,
        "pattern": "！",
        "description": "遇到感叹号时断句",
        "enabled": True,
        "priority": 1,
        "break_position": "after"
    },
    {
        "name": "然后断句",
        "rule_type": RuleType.KEYWORD,
        "pattern": "然后",
        "description": "在'然后'前断句",
        "enabled": True,
        "priority": 2,
        "break_position": "before"
    },
    {
        "name": "接下来断句",
        "rule_type": RuleType.KEYWORD,
        "pattern": "接下来",
        "description": "在'接下来'前断句",
        "enabled": True,
        "priority": 2,
        "break_position": "before"
    },
    {
        "name": "另外断句",
        "rule_type": RuleType.KEYWORD,
        "pattern": "另外",
        "description": "在'另外'前断句",
        "enabled": True,
        "priority": 2,
        "break_position": "before"
    },
    {
        "name": "还有断句",
        "rule_type": RuleType.KEYWORD,
        "pattern": "还有",
        "description": "在'还有'前断句",
        "enabled": True,
        "priority": 2,
        "break_position": "before"
    },
    {
        "name": "同时断句",
        "rule_type": RuleType.KEYWORD,
        "pattern": "同时",
        "description": "在'同时'前断句",
        "enabled": True,
        "priority": 2,
        "break_position": "before"
    },
    {
        "name": "但是断句",
        "rule_type": RuleType.KEYWORD,
        "pattern": "但是",
        "description": "在'但是'前断句",
        "enabled": True,
        "priority": 2,
        "break_position": "before"
    },
    {
        "name": "不过断句",
        "rule_type": RuleType.KEYWORD,
        "pattern": "不过",
        "description": "在'不过'前断句",
        "enabled": True,
        "priority": 2,
        "break_position": "before"
    },
    {
        "name": "语气词-啊",
        "rule_type": RuleType.MOOD_WORD,
        "pattern": "啊",
        "description": "遇到'啊'时在其后断句",
        "enabled": True,
        "priority": 3,
        "break_position": "after"
    },
    {
        "name": "语气词-呢",
        "rule_type": RuleType.MOOD_WORD,
        "pattern": "呢",
        "description": "遇到'呢'时在其后断句",
        "enabled": True,
        "priority": 3,
        "break_position": "after"
    },
    {
        "name": "语气词-吧",
        "rule_type": RuleType.MOOD_WORD,
        "pattern": "吧",
        "description": "遇到'吧'时在其后断句",
        "enabled": True,
        "priority": 3,
        "break_position": "after"
    },
]


class RuleManager:
    def __init__(self, config_file: Optional[str] = None):
        if config_file is None:
            config_file = os.path.join(
                os.path.dirname(__file__),
                'rules.json'
            )
        self.config_file = config_file
        self.rules: List[SentenceRule] = []
        self._next_id = 1
        self._load_rules()

    def _load_rules(self):
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.rules = [SentenceRule.from_dict(r) for r in data]
                    if self.rules:
                        self._next_id = max(r.id for r in self.rules) + 1
            except (json.JSONDecodeError, KeyError):
                self._init_default_rules()
        else:
            self._init_default_rules()

    def _init_default_rules(self):
        now = datetime.now().isoformat()
        for i, rule_data in enumerate(DEFAULT_RULES):
            rule = SentenceRule(
                id=i + 1,
                name=rule_data["name"],
                rule_type=rule_data["rule_type"],
                pattern=rule_data["pattern"],
                description=rule_data["description"],
                enabled=rule_data["enabled"],
                priority=rule_data["priority"],
                break_position=rule_data["break_position"],
                created_at=now,
                updated_at=now
            )
            self.rules.append(rule)
        self._next_id = len(DEFAULT_RULES) + 1
        self._save_rules()

    def _save_rules(self):
        os.makedirs(os.path.dirname(self.config_file), exist_ok=True)
        with open(self.config_file, 'w', encoding='utf-8') as f:
            json.dump([r.to_dict() for r in self.rules], f, ensure_ascii=False, indent=2)

    def get_all_rules(self) -> List[SentenceRule]:
        return sorted(self.rules, key=lambda r: (r.priority, r.id))

    def get_enabled_rules(self) -> List[SentenceRule]:
        return sorted(
            [r for r in self.rules if r.enabled],
            key=lambda r: (r.priority, r.id)
        )

    def get_rule_by_id(self, rule_id: int) -> Optional[SentenceRule]:
        for rule in self.rules:
            if rule.id == rule_id:
                return rule
        return None

    def add_rule(
        self,
        name: str,
        rule_type: RuleType,
        pattern: str,
        description: str = "",
        priority: int = 10,
        break_position: str = "after"
    ) -> SentenceRule:
        now = datetime.now().isoformat()
        rule = SentenceRule(
            id=self._next_id,
            name=name,
            rule_type=rule_type,
            pattern=pattern,
            description=description,
            enabled=True,
            priority=priority,
            break_position=break_position,
            created_at=now,
            updated_at=now
        )
        self.rules.append(rule)
        self._next_id += 1
        self._save_rules()
        return rule

    def update_rule(
        self,
        rule_id: int,
        name: Optional[str] = None,
        rule_type: Optional[RuleType] = None,
        pattern: Optional[str] = None,
        description: Optional[str] = None,
        enabled: Optional[bool] = None,
        priority: Optional[int] = None,
        break_position: Optional[str] = None
    ) -> Optional[SentenceRule]:
        rule = self.get_rule_by_id(rule_id)
        if rule is None:
            return None
        
        if name is not None:
            rule.name = name
        if rule_type is not None:
            rule.rule_type = rule_type
        if pattern is not None:
            rule.pattern = pattern
        if description is not None:
            rule.description = description
        if enabled is not None:
            rule.enabled = enabled
        if priority is not None:
            rule.priority = priority
        if break_position is not None:
            rule.break_position = break_position
        
        rule.updated_at = datetime.now().isoformat()
        self._save_rules()
        return rule

    def delete_rule(self, rule_id: int) -> bool:
        rule = self.get_rule_by_id(rule_id)
        if rule is None:
            return False
        self.rules.remove(rule)
        self._save_rules()
        return True

    def toggle_rule(self, rule_id: int) -> Optional[SentenceRule]:
        rule = self.get_rule_by_id(rule_id)
        if rule is None:
            return None
        rule.enabled = not rule.enabled
        rule.updated_at = datetime.now().isoformat()
        self._save_rules()
        return rule

    def reset_to_default(self):
        self.rules = []
        self._next_id = 1
        self._init_default_rules()
