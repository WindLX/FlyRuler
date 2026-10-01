declare module "markdown-it-texmath" {
    import type MarkdownIt from "markdown-it";

    interface TexmathOptions {
        engine?: {
            renderToString: (tex: string, options?: Record<string, unknown>) => string;
        };
        delimiters?: "dollars" | "brackets" | "gitlab" | "julia" | "kramdown" | string;
        katexOptions?: Record<string, unknown>;
    }

    function texmath(md: MarkdownIt, options?: TexmathOptions): void;

    export default texmath;
}
