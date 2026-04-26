declare module "tough-cookie" {
  export class Cookie {
    static parse(cookieString: string): Cookie | undefined;
    key: string;
    value: string;
    domain: string | null;
    path: string | null;
  }
}
