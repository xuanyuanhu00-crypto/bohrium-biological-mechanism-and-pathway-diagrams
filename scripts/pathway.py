#!/usr/bin/env python3
"""Validate a source-linked biological pathway specification and render editable SVG."""

import argparse
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import schematic


ENTITY_KINDS = {'gene', 'rna', 'protein', 'complex', 'family', 'ligand', 'metabolite',
                'receptor', 'cell', 'process', 'phenotype', 'other'}
RELATIONS = {
    'activation': ('arrow', '#176552', False, 'Activation'),
    'inhibition': ('bar', '#992E46', False, 'Inhibition'),
    'binding': ('none', '#65517D', False, 'Binding'),
    'association': ('none', '#536579', False, 'Association'),
    'phosphorylation': ('arrow', '#744A24', False, 'Phosphorylation'),
    'dephosphorylation': ('arrow', '#744A24', False, 'Dephosphorylation'),
    'ubiquitination': ('arrow', '#744A24', False, 'Ubiquitination'),
    'modification': ('arrow', '#744A24', False, 'Modification'),
    'recruitment': ('arrow', '#4A5A86', False, 'Recruitment'),
    'translocation': ('arrow', '#355C85', False, 'Translocation'),
    'expression': ('arrow', '#30575D', False, 'Expression'),
    'flow': ('arrow', '#305374', False, 'Flow or sequence'),
    'uncertain': ('none', '#6C5979', True, 'Unresolved relation'),
}
LABEL_BY_KIND = {kind: RELATIONS[kind][3] for kind in ('binding', 'phosphorylation', 'dephosphorylation',
                 'ubiquitination', 'modification', 'recruitment', 'translocation', 'expression')}


def keyed(items, label):
    result = {item['id']: item for item in items}
    if len(result) != len(items):
        raise ValueError(f'duplicate {label} identifiers')
    return result


def require_evidence(item):
    if not isinstance(item.get('evidence'), list) or not item['evidence']:
        raise ValueError(f'{item["id"]}: an explicit source locator is required')


def region_graph(regions):
    groups = []
    for key, region in regions.items():
        require_evidence(region)
        if region['kind'] not in ('compartment', 'membrane'):
            raise ValueError(f'{key}: region kind must be compartment or membrane')
        if region.get('parent'):
            parent = regions.get(region['parent'])
            if not parent or parent is region or parent['kind'] != 'compartment':
                raise ValueError(f'{key}: missing or invalid parent compartment')
            if not schematic.contains(schematic.box(parent), schematic.box(region)):
                raise ValueError(f'{key}: child region does not fit within the declared parent')
        fill = '#D9E8E3' if region['kind'] == 'membrane' else '#F0F5F8'
        groups.append({**region, 'fill': region.get('fill', fill)})

    def depth(region):
        seen = {region['id']}
        parent = region.get('parent')
        while parent:
            if parent in seen:
                raise ValueError(f'{region["id"]}: cycle in parent compartments')
            seen.add(parent)
            parent = regions[parent].get('parent')
        return len(seen)

    return sorted(groups, key=depth)


def node_graph(entities, regions):
    nodes = []
    eligible = {key for key, region in regions.items() if region['kind'] == 'compartment'}
    for key, node in entities.items():
        require_evidence(node)
        if node['kind'] not in ENTITY_KINDS:
            raise ValueError(f'{key}: unsupported entity kind {node["kind"]!r}')
        location = node.get('location')
        spans = node.get('spans', [])
        if spans:
            if node['kind'] not in ('protein', 'receptor', 'complex') or location:
                raise ValueError(f'{key}: declare a supported membrane-spanning entity without a single location')
            membrane = regions.get(node.get('membrane'))
            if not isinstance(spans, list) or len(set(spans)) != 2 or len(spans) != 2 or not set(spans) <= eligible:
                raise ValueError(f'{key}: specify two distinct compartment IDs for a spanning node')
            if not membrane or membrane['kind'] != 'membrane':
                raise ValueError(f'{key}: specify the membrane boundary ID')
            entity_box = schematic.box(node)
            if not all(schematic.overlaps(entity_box, schematic.box(regions[region])) for region in [*spans, membrane['id']]):
                raise ValueError(f'{key}: spanning entity must overlap both compartments and the membrane')
            first, second = map(lambda name: schematic.box(regions[name]), spans)
            if schematic.overlaps(first, second):
                raise ValueError(f'{key}: the two sides of a spanning membrane must be distinct regions')
        elif node.get('membrane'):
            raise ValueError(f'{key}: specify both sides for a membrane-spanning node')
        elif location:
            if location not in eligible or not schematic.contains(schematic.box(regions[location]), schematic.box(node)):
                raise ValueError(f'{key}: entity box is not contained by its declared compartment {location!r}')
        if node.get('typography', 'plain') not in ('plain', 'italic'):
            raise ValueError(f'{key}: typography must be plain or italic')
        visible = node['label']
        if 'display_qualifier' in node:
            qualifier = node['display_qualifier']
            if not isinstance(qualifier, str) or not qualifier.strip() or '\n' in qualifier:
                raise ValueError(f'{key}: specify a single nonempty display qualifier from the source')
            lines = visible.splitlines() if isinstance(visible, str) else list(visible)
            visible = lines + [qualifier]
        nodes.append({**node, 'label': visible, **({'group': location} if location else {})})
    return nodes


def condition_caption(edge):
    explicit = edge.get('condition_label')
    if explicit is not None:
        if not isinstance(explicit, str) or not explicit.strip():
            raise ValueError(f'{edge["id"]}: condition_label must be nonempty text')
        return ' '.join(explicit.split())
    condition = edge.get('condition')
    return ' '.join(condition.split()) if isinstance(condition, str) and condition.strip() else None


def edge_graph(interactions, entities):
    edges = []
    for key, edge in interactions.items():
        require_evidence(edge)
        kind = edge['kind']
        if kind not in RELATIONS:
            raise ValueError(f'{key}: unsupported biological interaction {kind!r}')
        source_id, target_id = edge['source'], edge['target']
        if source_id not in entities or target_id not in entities:
            raise ValueError(f'{key}: link both endpoints to known entity IDs')
        direction = 'unknown' if kind == 'uncertain' else 'undirected' if kind in ('association', 'binding') else 'directed'
        if edge.get('direction', direction) != direction:
            raise ValueError(f'{key}: {kind} uses {direction} direction semantics')
        directness = edge.get('directness', 'unspecified')
        if directness not in ('direct', 'indirect', 'unspecified'):
            raise ValueError(f'{key}: use direct, indirect or unspecified directness')
        if kind == 'translocation':
            a, b = entities[source_id], entities[target_id]
            if not a.get('entity_ref') or a.get('entity_ref') != b.get('entity_ref'):
                raise ValueError(f'{key}: use the same entity_ref for both translocation states')
            kinds = {entity['kind'] for entity in (a, b)}
            if len(kinds) > 1 and kinds != {'protein', 'receptor'}:
                raise ValueError(f'{key}: both translocation states must represent the same biological entity kind')
            if a.get('species') and b.get('species') and a['species'] != b['species']:
                raise ValueError(f'{key}: specify consistent species for the translocated entity')
            if not a.get('location') or not b.get('location') or a['location'] == b['location']:
                raise ValueError(f'{key}: translocation requires distinct source and destination compartments')
        label = edge.get('label', LABEL_BY_KIND.get(kind))
        caption = condition_caption(edge)
        if caption and caption != label:
            label = f'{label} · {caption}' if label else caption
        edges.append({**edge, 'direction': direction, 'directness': directness, 'label': label,
                      'visible_condition': caption, 'place_label_along_route': bool(caption),
                      'dashed': directness == 'indirect' or RELATIONS[kind][2]})
    return edges


def assign_parallel_ports(edges, nodes):
    """Keep separate relationships visible where they meet the same pair of nodes."""
    boxes = {node['id']: schematic.box(node) for node in nodes}
    pairs = {}
    warnings = []
    for edge in edges:
        edge.pop('parallel_lane_offset', None)
        endpoints = (edge['source'], edge['target'])
        if endpoints[0] != endpoints[1] and not {'via', 'source_port', 'target_port'} & edge.keys():
            pairs.setdefault(tuple(sorted(endpoints)), []).append(edge)
    for (left, right), group in pairs.items():
        if len(group) < 2:
            continue
        x, y, width, height = boxes[left]
        a, b, w, h = boxes[right]
        horizontal = abs(a + w / 2 - x - width / 2) >= abs(b + h / 2 - y - height / 2)
        face = min(height, h) if horizontal else min(width, w)
        space = max(0, face - 20) / (len(group) - 1)
        ideal = max(schematic.number(edge.get('font_size', 15), 'font_size', True) for edge in group) + 12
        spacing = min(ideal, space)
        if spacing < 16:
            warnings.append(f'{left}, {right}: little room for {len(group)} parallel relations; '
                            'enlarge the facing sides or specify separate ports and waypoints')
        if spacing:
            middle = (len(group) - 1) / 2
            for index, edge in enumerate(sorted(group, key=lambda item: item['id'])):
                edge['parallel_lane_offset'] = (index - middle) * spacing
    return warnings


def compile_pathway(spec, base_dir):
    regions = keyed(spec.get('compartments', []), 'compartment')
    entities = keyed(spec['entities'], 'entity')
    interactions = keyed(spec['interactions'], 'interaction')
    groups = region_graph(regions)
    nodes = node_graph(entities, regions)
    edges = edge_graph(interactions, entities)
    lane_warnings = assign_parallel_ports(edges, nodes)
    drawing = {**spec, 'groups': groups, 'nodes': nodes, 'edges': edges, 'legend': spec.get('legend', True)}
    original_kinds = schematic.KINDS
    try:
        schematic.KINDS = RELATIONS
        svg, geometry = schematic.compose(drawing, base_dir)
    finally:
        schematic.KINDS = original_kinds
    condition_edges = {f'figure-label-{edge["id"]}': edge for edge in edges if edge['visible_condition']}
    for element in svg.iter():
        ident = element.get('id')
        if ident in entities:
            record = entities[ident]
            element.set('data-entity-kind', record['kind'])
            if record.get('display_qualifier'):
                element.set('data-display-qualifier', record['display_qualifier'])
            if record.get('location'):
                element.set('data-compartment', record['location'])
            if record.get('spans'):
                element.set('data-membrane', record['membrane'])
                element.set('data-spans', ' '.join(record['spans']))
            if record.get('typography') == 'italic':
                for label in element.iterfind(f'{{{schematic.SVG}}}text'):
                    label.set('font-style', 'italic')
        if ident in interactions:
            element.set('data-interaction-kind', interactions[ident]['kind'])
        if ident in condition_edges:
            edge = condition_edges[ident]
            element.set('data-condition', edge['visible_condition'])
            element.set('data-evidence', ' '.join(edge['evidence']))
    relation_map = {}
    for edge in edges:
        end, default_color, _, meaning = RELATIONS[edge['kind']]
        relation_map[edge['id']] = {k: val for k, val in edge.items()
                                    if k not in ('place_label_along_route', 'parallel_lane_offset')}
        relation_map[edge['id']]['visual_encoding'] = {
            'endpoint': end, 'meaning': meaning, 'dashed': edge['dashed'], 'stroke': edge.get('stroke', default_color),
            'condition_svg_id': f'figure-label-{edge["id"]}' if edge['visible_condition'] else None,
        }
        if 'parallel_lane_offset' in edge:
            relation_map[edge['id']]['visual_encoding']['parallel_port_offset'] = edge['parallel_lane_offset']
    warnings = [*geometry['warnings'], *lane_warnings]
    displays = {}
    for key, entity in entities.items():
        caption = entity['label']
        name = ' '.join((caption if isinstance(caption, str) else ' '.join(caption)).split())
        display = (name + ' ' + entity.get('display_qualifier', '')).strip()
        displays.setdefault(display, []).append(key)
    for label, keys in displays.items():
        if len({entities[k]['kind'] for k in keys}) > 1:
            warnings.append(f'{", ".join(keys)}: different entity kinds share the visible label {label!r}. '
                            'Use source-supported display_qualifier values to disambiguate')
    warnings.extend(f'{node["id"]}: compartment omitted in assessed layout' for node in nodes
                    if regions and not node.get('location') and not node.get('spans'))
    warnings.extend(f'{edge["id"]}: structured condition needs a sourced condition_label for display'
                    for edge in edges if edge.get('condition') and not edge['visible_condition'])
    content = {'version': '1.0.0', 'evidence': geometry['evidence'], 'compartments': regions,
               'entities': entities, 'interactions': relation_map, 'warnings': warnings}
    return svg, content


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('spec', type=Path)
    parser.add_argument('--svg', type=Path, required=True)
    parser.add_argument('--audit', type=Path, required=True)
    args = parser.parse_args()
    try:
        spec = json.loads(args.spec.read_text(encoding='utf-8-sig'))
        diagram, content = compile_pathway(spec, args.spec.resolve().parent)
        if len({args.spec.resolve(), args.svg.resolve(), args.audit.resolve()}) != 3:
            raise ValueError('spec, SVG and audit must have separate paths')
        args.svg.parent.mkdir(parents=True, exist_ok=True)
        args.audit.parent.mkdir(parents=True, exist_ok=True)
        ET.indent(diagram, space='  ')
        ET.ElementTree(diagram).write(args.svg, encoding='utf-8', xml_declaration=True)
        args.audit.write_text(json.dumps(content, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(json.dumps({'svg': str(args.svg), 'warnings': content['warnings']}, ensure_ascii=True))
    except (OSError, TypeError, KeyError, ValueError) as error:
        parser.exit(2, f'pathway: {error}\n')


if __name__ == '__main__':
    main()
