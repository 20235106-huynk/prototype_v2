"use client";

import {
  defineBlock,
  definePackage,
  Line,
  Picture,
  Raster,
  Shape,
  Sound,
  Step,
  Text,
} from "@core/contract";
import type { Card, Pair } from "./types.gen";

/** Hai thẻ và đường nối. Vế phải hiện sẵn, bấm thì hiện đường nối. */
function PairRow({ pair }: { pair: Pair }) {
  return (
    <div style={{ display: "flex", justifyContent: "space-between" }}>
      <Shape name={`${pair.id}-left`} fill="primary_soft" border="primary" place={{ width: 560 }}>
        <Text>{pair.left}</Text>
      </Shape>
      <Shape name={`${pair.id}-right`} border="muted" place={{ width: 560 }}>
        <Text>{pair.right}</Text>
      </Shape>
      <Step id={pair.id}>
        <Line from={`${pair.id}-left`} to={`${pair.id}-right`} color="danger" arrow />
      </Step>
    </div>
  );
}

export default definePackage({
  id: "sample",
  blocks: [
    defineBlock<Card>({
      type: "sample.card",
      label: "Thẻ mẫu",
      create: () => ({
        items: [{ kind: "word", id: "a", text: "Chữ mẫu" }],
        size: 1,
        picture: null,
        sound: null,
      }),
      Canvas: ({ data }) => (
        <div style={{ display: "grid", gap: 24 }}>
          <div style={{ display: "flex", gap: 32, alignItems: "center" }}>
            {data.sound && <Sound file={data.sound} label="Nghe tiếng mẫu" start={0.2} end={0.8} />}
            {data.picture && (
              <Picture file={data.picture} alt="Hình mẫu" place={{ width: 320, height: 180 }} />
            )}
            <Raster alt={`${data.size} vòng tròn`}>
              <svg width={data.size * 100} height={100} style={{ display: "block" }}>
                {Array.from({ length: data.size }, (_, index) => (
                  <circle key={index} cx={50 + index * 100} cy={50} r={40} fill="#0F4C81" />
                ))}
              </svg>
            </Raster>
          </div>
          {data.items.map((item) =>
            item.kind === "word" ? (
              <Text key={item.id} bold>
                {item.text}
              </Text>
            ) : (
              <PairRow key={item.id} pair={item} />
            ),
          )}
        </div>
      ),
    }),
  ],
});
