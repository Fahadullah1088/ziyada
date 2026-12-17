export type CarArt = {
  shots: string[];
  position?: string;
};

const CARS: Record<string, CarArt> = {
  Monjaro: { shots: ["/cars/hero-wide.jpg", "/cars/monjaro-interior.jpg", "/cars/monjaro-grille.jpg"] },
  Coolray: { shots: ["/cars/coolray.jpg", "/cars/coolray-2.jpg"] },
  Cityray: { shots: ["/cars/cityray.jpg", "/cars/cityray-sunset.jpg"] },
  Preface: { shots: ["/cars/preface-2.jpg", "/cars/preface-3.jpg"] },
  Okavango: { shots: ["/cars/okavango.jpg"], position: "center 42%" },
  Starray: { shots: ["/cars/starray.jpg", "/cars/starray-2.jpg"] },
  "Geometry C": { shots: ["/cars/geometry.jpg", "/cars/geometry-2.jpg"] },
  Tugella: { shots: ["/cars/tugella.jpg", "/cars/tugella-2.jpg"] },
  "GX3 Pro": { shots: ["/cars/gx3.jpg"] },
};

export const MODEL_ORDER = ["Monjaro", "Coolray", "Cityray", "Preface", "Okavango", "Starray", "Tugella", "Geometry C", "GX3 Pro"];

export function carArt(modelEn?: string): CarArt {
  return CARS[modelEn || ""] || CARS.Coolray;
}
