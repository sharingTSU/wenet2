import os
import sys
import tempfile
from flask import Flask, render_template, jsonify, request
from flask_cors import CORS

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

try:
    from rule_manager import RuleManager, RuleType
    from sentence_segmenter import SentenceSegmenter
except ImportError:
    from sentence_segmenter.rule_manager import RuleManager, RuleType
    from sentence_segmenter.sentence_segmenter import SentenceSegmenter


app = Flask(__name__)
CORS(app)

rule_manager = RuleManager()
sentence_segmenter = SentenceSegmenter(rule_manager=rule_manager)

asr_model = None
punc_model = None


def init_models():
    global asr_model, punc_model
    
    try:
        from wenet.cli.punc_model import load_model as load_punc_model
        punc_model = load_punc_model()
        print("Punctuation model loaded successfully")
    except Exception as e:
        print(f"Warning: Failed to load punctuation model: {e}")
        punc_model = None
    
    try:
        from wenet.cli.model import load_model
        asr_model = load_model('wenetspeech', device='cpu')
        print("ASR model loaded successfully")
    except Exception as e:
        print(f"Warning: Failed to load ASR model: {e}")
        asr_model = None


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/rules', methods=['GET'])
def get_rules():
    rules = rule_manager.get_all_rules()
    return jsonify({
        'success': True,
        'rules': [r.to_dict() for r in rules]
    })


@app.route('/api/rules/enabled', methods=['GET'])
def get_enabled_rules():
    rules = rule_manager.get_enabled_rules()
    return jsonify({
        'success': True,
        'rules': [r.to_dict() for r in rules]
    })


@app.route('/api/rules/<int:rule_id>', methods=['GET'])
def get_rule(rule_id):
    rule = rule_manager.get_rule_by_id(rule_id)
    if rule is None:
        return jsonify({'success': False, 'message': 'Rule not found'}), 404
    return jsonify({'success': True, 'rule': rule.to_dict()})


@app.route('/api/rules', methods=['POST'])
def create_rule():
    data = request.get_json()
    
    try:
        rule_type = RuleType(data.get('rule_type', 'keyword'))
    except ValueError:
        return jsonify({'success': False, 'message': 'Invalid rule type'}), 400
    
    name = data.get('name', '')
    pattern = data.get('pattern', '')
    
    if not name or not pattern:
        return jsonify({'success': False, 'message': 'Name and pattern are required'}), 400
    
    rule = rule_manager.add_rule(
        name=name,
        rule_type=rule_type,
        pattern=pattern,
        description=data.get('description', ''),
        priority=data.get('priority', 10),
        break_position=data.get('break_position', 'after')
    )
    
    return jsonify({'success': True, 'rule': rule.to_dict()}), 201


@app.route('/api/rules/<int:rule_id>', methods=['PUT'])
def update_rule(rule_id):
    data = request.get_json()
    
    update_kwargs = {}
    
    if 'name' in data:
        update_kwargs['name'] = data['name']
    if 'rule_type' in data:
        try:
            update_kwargs['rule_type'] = RuleType(data['rule_type'])
        except ValueError:
            return jsonify({'success': False, 'message': 'Invalid rule type'}), 400
    if 'pattern' in data:
        update_kwargs['pattern'] = data['pattern']
    if 'description' in data:
        update_kwargs['description'] = data['description']
    if 'enabled' in data:
        update_kwargs['enabled'] = data['enabled']
    if 'priority' in data:
        update_kwargs['priority'] = data['priority']
    if 'break_position' in data:
        update_kwargs['break_position'] = data['break_position']
    
    rule = rule_manager.update_rule(rule_id, **update_kwargs)
    
    if rule is None:
        return jsonify({'success': False, 'message': 'Rule not found'}), 404
    
    return jsonify({'success': True, 'rule': rule.to_dict()})


@app.route('/api/rules/<int:rule_id>', methods=['DELETE'])
def delete_rule(rule_id):
    success = rule_manager.delete_rule(rule_id)
    if not success:
        return jsonify({'success': False, 'message': 'Rule not found'}), 404
    return jsonify({'success': True, 'message': 'Rule deleted'})


@app.route('/api/rules/<int:rule_id>/toggle', methods=['POST'])
def toggle_rule(rule_id):
    rule = rule_manager.toggle_rule(rule_id)
    if rule is None:
        return jsonify({'success': False, 'message': 'Rule not found'}), 404
    return jsonify({'success': True, 'rule': rule.to_dict()})


@app.route('/api/rules/reset', methods=['POST'])
def reset_rules():
    rule_manager.reset_to_default()
    return jsonify({'success': True, 'message': 'Rules reset to defaults'})


@app.route('/api/segment', methods=['POST'])
def segment_text():
    data = request.get_json()
    text = data.get('text', '')
    use_punctuation = data.get('use_punctuation', True)
    
    if not text:
        return jsonify({'success': False, 'message': 'Text is required'}), 400
    
    if use_punctuation and punc_model is not None:
        processed_text = punc_model(text)
    else:
        processed_text = text
    
    segmenter = SentenceSegmenter(rule_manager=rule_manager)
    result = segmenter.segment_to_dict(processed_text, use_punctuation=False)
    result['original_text'] = text
    result['processed_text'] = processed_text
    
    return jsonify({'success': True, 'result': result})


@app.route('/api/recognize', methods=['POST'])
def recognize_audio():
    if 'audio' not in request.files:
        return jsonify({'success': False, 'message': 'No audio file provided'}), 400
    
    audio_file = request.files['audio']
    
    with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as tmp:
        audio_file.save(tmp.name)
        tmp_path = tmp.name
    
    try:
        if asr_model is not None:
            result = asr_model.transcribe(tmp_path)
            text = result.text
        else:
            return jsonify({
                'success': False,
                'message': 'ASR model not available'
            }), 500
    finally:
        os.unlink(tmp_path)
    
    use_punctuation = request.form.get('use_punctuation', 'true').lower() == 'true'
    do_segment = request.form.get('do_segment', 'true').lower() == 'true'
    
    processed_text = text
    if use_punctuation and punc_model is not None:
        processed_text = punc_model(text)
    
    segment_result = None
    if do_segment:
        segmenter = SentenceSegmenter(rule_manager=rule_manager)
        segment_result = segmenter.segment_to_dict(processed_text, use_punctuation=False)
        segment_result['original_text'] = text
        segment_result['processed_text'] = processed_text
    
    return jsonify({
        'success': True,
        'text': text,
        'processed_text': processed_text,
        'segment_result': segment_result
    })


@app.route('/api/rule-types', methods=['GET'])
def get_rule_types():
    return jsonify({
        'success': True,
        'types': [
            {'value': rt.value, 'name': rt.name, 'description': _get_type_description(rt)}
            for rt in RuleType
        ]
    })


def _get_type_description(rule_type: RuleType) -> str:
    descriptions = {
        RuleType.KEYWORD: '基于关键词匹配，在关键词前后断句',
        RuleType.PUNCTUATION: '基于标点符号断句',
        RuleType.MOOD_WORD: '基于语气词断句',
        RuleType.REGEX: '基于正则表达式匹配断句',
        RuleType.LENGTH: '基于句子长度断句',
    }
    return descriptions.get(rule_type, '')


@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({
        'success': True,
        'asr_model_loaded': asr_model is not None,
        'punc_model_loaded': punc_model is not None,
        'rule_count': len(rule_manager.get_all_rules()),
        'rule_enabled_count': len(rule_manager.get_enabled_rules()),
        'full_mode': asr_model is not None or punc_model is not None
    })


if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='Sentence Segmenter Web Server')
    parser.add_argument('--port', type=int, default=5000, help='Server port')
    parser.add_argument('--host', type=str, default='0.0.0.0', help='Server host')
    parser.add_argument('--no-models', action='store_true', help='Do not load ASR and punc models')
    parser.add_argument('--debug', action='store_true', help='Enable debug mode')
    
    args = parser.parse_args()
    
    if not args.no_models:
        print("Loading models...")
        init_models()
    
    print(f"Starting server on {args.host}:{args.port}")
    app.run(host=args.host, port=args.port, debug=args.debug, threaded=True)
