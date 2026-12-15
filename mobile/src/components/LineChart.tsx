import { useState } from 'react';
import { Text, View, type LayoutChangeEvent } from 'react-native';
import Svg, { Line, Polyline } from 'react-native-svg';

import { formatDate } from '@/lib/format';
import { formatRate } from '@/lib/money';

import { colors } from './theme';
import { styles } from './ui';

type Point = { effectiveDate: string; mid: string };

/**
 * Prosty wykres liniowy kursu średniego (FR-05).
 * Number() jest tu dopuszczalny: liczby służą tylko do wyliczenia pikseli, nie do pieniędzy.
 */
export function LineChart({ points, height = 180 }: { points: Point[]; height?: number }) {
  const [width, setWidth] = useState(0);
  const onLayout = (e: LayoutChangeEvent) => setWidth(e.nativeEvent.layout.width);

  if (points.length < 2) {
    return <Text style={styles.muted}>Za mało notowań, aby narysować wykres.</Text>;
  }

  const values = points.map((p) => Number(p.mid));
  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = max - min || 1; // płaska linia, gdy wszystkie kursy równe
  const pad = 8;

  const coords = values
    .map((v, i) => {
      const x = pad + (i / (values.length - 1)) * (width - 2 * pad);
      const y = pad + (1 - (v - min) / range) * (height - 2 * pad);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(' ');

  const maxPoint = points[values.indexOf(max)];
  const minPoint = points[values.indexOf(min)];

  return (
    <View>
      <View onLayout={onLayout} style={{ height }}>
        {width > 0 && (
          <Svg width={width} height={height}>
            <Line x1={pad} x2={width - pad} y1={pad} y2={pad} stroke={colors.border} strokeDasharray="4 4" />
            <Line x1={pad} x2={width - pad} y1={height - pad} y2={height - pad} stroke={colors.border} strokeDasharray="4 4" />
            <Polyline points={coords} fill="none" stroke={colors.primary} strokeWidth={2.5} strokeLinejoin="round" />
          </Svg>
        )}
      </View>
      <View style={{ flexDirection: 'row', justifyContent: 'space-between' }}>
        <Text style={styles.muted}>{formatDate(points[0].effectiveDate)}</Text>
        <Text style={styles.muted}>{formatDate(points[points.length - 1].effectiveDate)}</Text>
      </View>
      <Text style={styles.muted}>
        maks. {formatRate(maxPoint.mid)} ({formatDate(maxPoint.effectiveDate)}) · min. {formatRate(minPoint.mid)} (
        {formatDate(minPoint.effectiveDate)})
      </Text>
    </View>
  );
}
