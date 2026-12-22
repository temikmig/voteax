// Сгенерировано из contracts/openapi.json. Обновление: pnpm contract:types.
export interface paths {
  "/api/v1/health/live": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Live */
    get: operations["healthLive"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/health/ready": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Ready */
    get: operations["healthReady"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/internal/cleanup": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Cleanup */
    get: operations["cleanupExpired"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/polls": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /** Create Poll */
    post: operations["createPoll"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/polls/{code}": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Get Poll */
    get: operations["getPoll"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/polls/{code}/host": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Get Host */
    get: operations["getHostPoll"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/polls/{code}/host/access": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /** Exchange Host */
    post: operations["exchangeHostAccess"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/polls/{code}/host/close": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /** Close Poll */
    post: operations["closePoll"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/polls/{code}/host/open": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /** Open Poll */
    post: operations["openPoll"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/polls/{code}/me": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Get Me */
    get: operations["getMyVote"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/polls/{code}/results": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    /** Results */
    get: operations["getPollResults"];
    put?: never;
    post?: never;
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/polls/{code}/votes": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /** Cast Vote */
    post: operations["castVote"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
  "/api/v1/session": {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    get?: never;
    put?: never;
    /** Open Session */
    post: operations["openSession"];
    delete?: never;
    options?: never;
    head?: never;
    patch?: never;
    trace?: never;
  };
}
export type webhooks = Record<string, never>;
export interface components {
  schemas: {
    /** CleanupBody */
    CleanupBody: {
      /** Polls */
      polls: number;
      /** Rate Buckets */
      rate_buckets: number;
    };
    /** CountBody */
    CountBody: {
      /** Count */
      count: number;
      /**
       * Id
       * Format: uuid
       */
      id: string;
      /** Label */
      label: string;
    };
    /** CreateBody */
    CreateBody: {
      /** Code */
      code: string;
      /**
       * Expires At
       * Format: date-time
       */
      expires_at: string;
      /** Host Url */
      host_url: string;
      state: components["schemas"]["PollState"];
    };
    /** CreatePayload */
    CreatePayload: {
      /** Options */
      options: string[];
      /** Question */
      question: string;
    };
    /** EmptyPayload */
    EmptyPayload: Record<string, never>;
    /** FieldIssue */
    FieldIssue: {
      /** Code */
      code: string;
      /** Field */
      field: string;
    };
    /** HealthStatus */
    HealthStatus: {
      /** Revision */
      revision: string;
      /**
       * Status
       * @enum {string}
       */
      status: "ok" | "not_ready";
    };
    /** HostBody */
    HostBody: {
      /** Code */
      code: string;
      /**
       * Expires At
       * Format: date-time
       */
      expires_at: string;
      /** Host Url */
      host_url: string;
      /** Options */
      options: components["schemas"]["OptionBody"][];
      /** Question */
      question: string;
      state: components["schemas"]["PollState"];
    };
    /** HostKeyPayload */
    HostKeyPayload: {
      /** Key */
      key: string;
    };
    /** OptionBody */
    OptionBody: {
      /**
       * Id
       * Format: uuid
       */
      id: string;
      /** Label */
      label: string;
      /** Position */
      position: number;
    };
    /** PollBody */
    PollBody: {
      /** Code */
      code: string;
      /**
       * Expires At
       * Format: date-time
       */
      expires_at: string;
      /** Options */
      options: components["schemas"]["OptionBody"][];
      /** Question */
      question: string;
      state: components["schemas"]["PollState"];
    };
    /**
     * PollState
     * @enum {string}
     */
    PollState: "draft" | "open" | "closed";
    /** ProblemBody */
    ProblemBody: {
      /** Code */
      code: string;
      /**
       * Errors
       * @default null
       */
      errors: components["schemas"]["FieldIssue"][] | null;
      /** Request Id */
      request_id: string;
      /** Status */
      status: number;
    };
    /** ReceiptBody */
    ReceiptBody: {
      /**
       * Created At
       * Format: date-time
       */
      created_at: string;
      /**
       * Option Id
       * Format: uuid
       */
      option_id: string;
    };
    /** ResultsBody */
    ResultsBody: {
      /** Options */
      options: components["schemas"]["CountBody"][];
      /** Question */
      question: string;
      state: components["schemas"]["PollState"];
      /** Total */
      total: number;
    };
    /** VotePayload */
    VotePayload: {
      /**
       * Option Id
       * Format: uuid
       */
      option_id: string;
    };
  };
  responses: never;
  parameters: never;
  requestBodies: never;
  headers: never;
  pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
  healthLive: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HealthStatus"];
        };
      };
    };
  };
  healthReady: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HealthStatus"];
        };
      };
      /** @description Service Unavailable */
      503: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HealthStatus"];
        };
      };
    };
  };
  cleanupExpired: {
    parameters: {
      query?: never;
      header?: never;
      path?: never;
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["CleanupBody"];
        };
      };
      /** @description Ошибка запроса */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      503: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
    };
  };
  createPoll: {
    parameters: {
      query?: never;
      header: {
        "Idempotency-Key": string;
        "X-Poll-Client": "voteax-web";
      };
      path?: never;
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["CreatePayload"];
      };
    };
    responses: {
      /** @description OK */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["CreateBody"];
        };
      };
      /** @description Successful Response */
      201: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["CreateBody"];
        };
      };
      /** @description Ошибка запроса */
      400: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      404: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      409: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      413: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      415: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      429: {
        headers: {
          "Retry-After"?: number;
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      503: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
    };
  };
  getPoll: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        code: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["PollBody"];
        };
      };
      /** @description Ошибка запроса */
      404: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      503: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
    };
  };
  getHostPoll: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        code: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["HostBody"];
        };
      };
      /** @description Ошибка запроса */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      404: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      503: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
    };
  };
  exchangeHostAccess: {
    parameters: {
      query?: never;
      header: {
        "X-Poll-Client": "voteax-web";
      };
      path: {
        code: string;
      };
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["HostKeyPayload"];
      };
    };
    responses: {
      /** @description Successful Response */
      204: {
        headers: {
          [name: string]: unknown;
        };
        content?: never;
      };
      /** @description Ошибка запроса */
      400: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      404: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      413: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      415: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      429: {
        headers: {
          "Retry-After"?: number;
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      503: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
    };
  };
  closePoll: {
    parameters: {
      query?: never;
      header: {
        "X-Poll-Client": "voteax-web";
      };
      path: {
        code: string;
      };
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["EmptyPayload"];
      };
    };
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ResultsBody"];
        };
      };
      /** @description Ошибка запроса */
      400: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      404: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      409: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      413: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      415: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      503: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
    };
  };
  openPoll: {
    parameters: {
      query?: never;
      header: {
        "X-Poll-Client": "voteax-web";
      };
      path: {
        code: string;
      };
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["EmptyPayload"];
      };
    };
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["PollBody"];
        };
      };
      /** @description Ошибка запроса */
      400: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      404: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      409: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      413: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      415: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      503: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
    };
  };
  getMyVote: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        code: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ReceiptBody"] | null;
        };
      };
      /** @description Ошибка запроса */
      404: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      503: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
    };
  };
  getPollResults: {
    parameters: {
      query?: never;
      header?: never;
      path: {
        code: string;
      };
      cookie?: never;
    };
    requestBody?: never;
    responses: {
      /** @description Successful Response */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ResultsBody"];
        };
      };
      /** @description Ошибка запроса */
      404: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      503: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
    };
  };
  castVote: {
    parameters: {
      query?: never;
      header: {
        "X-Poll-Client": "voteax-web";
      };
      path: {
        code: string;
      };
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["VotePayload"];
      };
    };
    responses: {
      /** @description OK */
      200: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ReceiptBody"];
        };
      };
      /** @description Successful Response */
      201: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/json": components["schemas"]["ReceiptBody"];
        };
      };
      /** @description Ошибка запроса */
      400: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      401: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      404: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      409: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      413: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      415: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      503: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
    };
  };
  openSession: {
    parameters: {
      query?: never;
      header: {
        "X-Poll-Client": "voteax-web";
      };
      path?: never;
      cookie?: never;
    };
    requestBody: {
      content: {
        "application/json": components["schemas"]["EmptyPayload"];
      };
    };
    responses: {
      /** @description Successful Response */
      204: {
        headers: {
          [name: string]: unknown;
        };
        content?: never;
      };
      /** @description Ошибка запроса */
      400: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      403: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      413: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      415: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      422: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
      /** @description Ошибка запроса */
      503: {
        headers: {
          [name: string]: unknown;
        };
        content: {
          "application/problem+json": components["schemas"]["ProblemBody"];
        };
      };
    };
  };
}
