const CUISINE_LABEL: Record<string, string> = {
  acai: "açaí",
  africana: "africana",
  arabe: "árabe",
  brasileira: "brasileira",
  chinesa: "chinesa",
  churrasco: "churrasco",
  coreana: "coreana",
  doces: "doces",
  francesa: "francesa",
  hamburguer: "hambúrguer",
  indiana: "indiana",
  italiana: "italiana",
  japonesa: "japonesa",
  lanches: "lanches",
  mariscos: "mariscos",
  mediterranea: "mediterrânea",
  mexicana: "mexicana",
  mineira: "mineira",
  nordestina: "nordestina",
  peruana: "peruana",
  pizza: "pizza",
  portuguesa: "portuguesa",
  saudavel: "saudável",
  vegetariana: "vegetariana",
};

export function cuisineLabel(name: string): string {
  return CUISINE_LABEL[name.toLowerCase()] ?? name;
}
