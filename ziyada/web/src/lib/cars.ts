export type CarArt = {
  shots: string[];
  position?: string;
};

const CARS: Record<string, CarArt> = {
  Tucson: { shots: ["/cars/hyundai-tucson.jpg"] },
  Palisade: { shots: ["/cars/hyundai-palisade.jpg"] },
  "Santa Fe": { shots: ["/cars/hyundai-santafe.jpg"] },
  Sonata: { shots: ["/cars/hyundai-sonata.jpg"] },
  Elantra: { shots: ["/cars/hyundai-elantra.jpg"] },
  Creta: { shots: ["/cars/hyundai-creta.jpg"] },
  Azera: { shots: ["/cars/hyundai-azera.jpg"] },
  Koleos: { shots: ["/cars/renault-koleos.jpg", "/cars/renault-koleos-2.jpg"] },
  Duster: { shots: ["/cars/renault-duster.jpg"], position: "68% center" },
  Arkana: { shots: ["/cars/renault-arkana.jpg"], position: "75% center" },
  Megane: { shots: ["/cars/renault-megane.jpg"], position: "72% 32%" },
  Monjaro: { shots: ["/cars/geely-monjaro.png"] },
  Coolray: { shots: ["/cars/geely-coolray.png"] },
  Cityray: { shots: ["/cars/geely-cityray.png"] },
  Preface: { shots: ["/cars/geely-preface.png"] },
  Starray: { shots: ["/cars/geely-starray.png"] },
  Tugella: { shots: ["/cars/geely-tugella.png"] },
  "GX3 Pro": { shots: ["/cars/geely-gx3.png"] },
};

export const MODEL_ORDER = [
  "Tucson", "Santa Fe", "Palisade", "Sonata", "Elantra", "Creta",
  "Koleos", "Duster", "Arkana", "Megane",
  "Monjaro", "Coolray", "Cityray", "Preface", "Starray",
];

export function carArt(modelEn?: string): CarArt {
  return CARS[modelEn || ""] || CARS.Tucson;
}
