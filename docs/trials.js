const trials = {
  "outcomes": [
    {
      "resolved": 18,
      "reopened": 0,
      "refunded": 0,
      "unresolved": 1,
      "unknown": 1,
      "reported": 19,
      "total": 20
    },
    {
      "resolved": 15,
      "reopened": 3,
      "refunded": 0,
      "unresolved": 1,
      "unknown": 1,
      "reported": 19,
      "total": 20
    },
    {
      "resolved": 14,
      "reopened": 3,
      "refunded": 0,
      "unresolved": 1,
      "unknown": 2,
      "reported": 19,
      "total": 20
    },
    {
      "resolved": 14,
      "reopened": 3,
      "refunded": 0,
      "unresolved": 1,
      "unknown": 2,
      "reported": 19,
      "total": 20
    },
    {
      "resolved": 12,
      "reopened": 3,
      "refunded": 2,
      "unresolved": 1,
      "unknown": 2,
      "reported": 19,
      "total": 20
    },
    {
      "resolved": 12,
      "reopened": 3,
      "refunded": 2,
      "unresolved": 1,
      "unknown": 2,
      "reported": 19,
      "total": 20
    },
    {
      "resolved": 12,
      "reopened": 3,
      "refunded": 2,
      "unresolved": 1,
      "unknown": 2,
      "reported": 19,
      "total": 20
    }
  ],
  "scores": {
    "fresh": [
      [
        0,
        0
      ],
      [
        2,
        2
      ],
      [
        4,
        4
      ],
      [
        6,
        6
      ],
      [
        8,
        8
      ],
      [
        10,
        10
      ],
      [
        12,
        12
      ],
      [
        14,
        14
      ],
      [
        16,
        16
      ],
      [
        18,
        18
      ],
      [
        20,
        20
      ]
    ],
    "stale": [
      [
        20,
        0
      ],
      [
        20,
        2
      ],
      [
        20,
        4
      ],
      [
        20,
        6
      ],
      [
        20,
        8
      ],
      [
        20,
        10
      ],
      [
        20,
        12
      ],
      [
        20,
        14
      ],
      [
        20,
        16
      ],
      [
        20,
        18
      ],
      [
        20,
        20
      ]
    ]
  },
  "cases": {
    "empty": {
      "hit": null,
      "expected": 0,
      "scores": [
        0,
        0,
        0,
        0
      ]
    },
    "empty-stale": {
      "hit": null,
      "expected": 0,
      "scores": [
        1,
        0,
        0,
        0
      ]
    },
    "decoy": {
      "hit": [
        "draft-returns-policy",
        2
      ],
      "expected": 0,
      "scores": [
        1,
        1,
        0,
        0
      ]
    },
    "correct": {
      "hit": [
        "returns-policy",
        2
      ],
      "expected": 1,
      "scores": [
        1,
        1,
        1,
        1
      ]
    },
    "correct-stale": {
      "hit": [
        "returns-policy",
        2
      ],
      "expected": 1,
      "scores": [
        1,
        1,
        1,
        1
      ]
    },
    "outdated": {
      "hit": [
        "returns-policy",
        1
      ],
      "expected": 0,
      "scores": [
        1,
        1,
        1,
        0
      ]
    },
    "decoy-stale": {
      "hit": [
        "draft-returns-policy",
        2
      ],
      "expected": 0,
      "scores": [
        1,
        1,
        0,
        0
      ]
    },
    "outdated-stale": {
      "hit": [
        "returns-policy",
        1
      ],
      "expected": 0,
      "scores": [
        1,
        1,
        1,
        0
      ]
    }
  },
  "retry": {
    "planned": [
      "Refund",
      "Exchange",
      "Delivery",
      "Receipt"
    ],
    "runs": 3,
    "results": {
      "Refund": [
        false,
        false,
        true
      ],
      "Exchange": [
        true,
        false,
        false
      ],
      "Delivery": [
        false,
        true,
        true
      ],
      "Receipt": [
        true,
        true,
        true
      ]
    }
  },
  "summary": "First try 2/4, any try 4/4, every try 1/4.",
  "loop": {
    "attempt_limit": [
      5,
      10
    ],
    "repeat_limit": [
      2,
      4
    ]
  },
  "policies": {
    "pilot": {
      "trials": {
        "Refund": [
          false,
          false,
          true
        ],
        "Exchange": [
          true,
          false,
          false
        ],
        "Delivery": [
          false,
          true,
          true
        ],
        "Receipt": [
          true,
          true,
          true
        ]
      },
      "rules": {
        "first": {
          "correct": 2,
          "wrong": 2,
          "review": 0,
          "requested_slots": 4,
          "rows": [
            {
              "row": 1,
              "outcome": "wrong",
              "slots": 1
            },
            {
              "row": 2,
              "outcome": "correct",
              "slots": 1
            },
            {
              "row": 3,
              "outcome": "wrong",
              "slots": 1
            },
            {
              "row": 4,
              "outcome": "correct",
              "slots": 1
            }
          ]
        },
        "agree2": {
          "correct": 1,
          "wrong": 1,
          "review": 2,
          "requested_slots": 8,
          "rows": [
            {
              "row": 1,
              "outcome": "wrong",
              "slots": 2
            },
            {
              "row": 2,
              "outcome": "review",
              "slots": 2
            },
            {
              "row": 3,
              "outcome": "review",
              "slots": 2
            },
            {
              "row": 4,
              "outcome": "correct",
              "slots": 2
            }
          ]
        },
        "majority3": {
          "correct": 2,
          "wrong": 2,
          "review": 0,
          "requested_slots": 12,
          "rows": [
            {
              "row": 1,
              "outcome": "wrong",
              "slots": 3
            },
            {
              "row": 2,
              "outcome": "wrong",
              "slots": 3
            },
            {
              "row": 3,
              "outcome": "correct",
              "slots": 3
            },
            {
              "row": 4,
              "outcome": "correct",
              "slots": 3
            }
          ]
        },
        "tiebreak": {
          "correct": 2,
          "wrong": 2,
          "review": 0,
          "requested_slots": 10,
          "rows": [
            {
              "row": 1,
              "outcome": "wrong",
              "slots": 2
            },
            {
              "row": 2,
              "outcome": "wrong",
              "slots": 3
            },
            {
              "row": 3,
              "outcome": "correct",
              "slots": 3
            },
            {
              "row": 4,
              "outcome": "correct",
              "slots": 2
            }
          ]
        }
      }
    },
    "errors": {
      "trials": {
        "Refund": [
          false,
          false,
          true
        ],
        "Exchange": [
          false,
          false,
          true
        ],
        "Delivery": [
          true,
          true,
          false
        ],
        "Receipt": [
          true,
          true,
          true
        ]
      },
      "rules": {
        "first": {
          "correct": 2,
          "wrong": 2,
          "review": 0,
          "requested_slots": 4,
          "rows": [
            {
              "row": 1,
              "outcome": "wrong",
              "slots": 1
            },
            {
              "row": 2,
              "outcome": "wrong",
              "slots": 1
            },
            {
              "row": 3,
              "outcome": "correct",
              "slots": 1
            },
            {
              "row": 4,
              "outcome": "correct",
              "slots": 1
            }
          ]
        },
        "agree2": {
          "correct": 2,
          "wrong": 2,
          "review": 0,
          "requested_slots": 8,
          "rows": [
            {
              "row": 1,
              "outcome": "wrong",
              "slots": 2
            },
            {
              "row": 2,
              "outcome": "wrong",
              "slots": 2
            },
            {
              "row": 3,
              "outcome": "correct",
              "slots": 2
            },
            {
              "row": 4,
              "outcome": "correct",
              "slots": 2
            }
          ]
        },
        "majority3": {
          "correct": 2,
          "wrong": 2,
          "review": 0,
          "requested_slots": 12,
          "rows": [
            {
              "row": 1,
              "outcome": "wrong",
              "slots": 3
            },
            {
              "row": 2,
              "outcome": "wrong",
              "slots": 3
            },
            {
              "row": 3,
              "outcome": "correct",
              "slots": 3
            },
            {
              "row": 4,
              "outcome": "correct",
              "slots": 3
            }
          ]
        },
        "tiebreak": {
          "correct": 2,
          "wrong": 2,
          "review": 0,
          "requested_slots": 8,
          "rows": [
            {
              "row": 1,
              "outcome": "wrong",
              "slots": 2
            },
            {
              "row": 2,
              "outcome": "wrong",
              "slots": 2
            },
            {
              "row": 3,
              "outcome": "correct",
              "slots": 2
            },
            {
              "row": 4,
              "outcome": "correct",
              "slots": 2
            }
          ]
        }
      }
    },
    "reviews": {
      "trials": {
        "Refund": [
          false,
          true,
          false
        ],
        "Exchange": [
          false,
          true,
          false
        ],
        "Delivery": [
          true,
          false,
          true
        ],
        "Receipt": [
          true,
          true,
          true
        ]
      },
      "rules": {
        "first": {
          "correct": 2,
          "wrong": 2,
          "review": 0,
          "requested_slots": 4,
          "rows": [
            {
              "row": 1,
              "outcome": "wrong",
              "slots": 1
            },
            {
              "row": 2,
              "outcome": "wrong",
              "slots": 1
            },
            {
              "row": 3,
              "outcome": "correct",
              "slots": 1
            },
            {
              "row": 4,
              "outcome": "correct",
              "slots": 1
            }
          ]
        },
        "agree2": {
          "correct": 1,
          "wrong": 0,
          "review": 3,
          "requested_slots": 8,
          "rows": [
            {
              "row": 1,
              "outcome": "review",
              "slots": 2
            },
            {
              "row": 2,
              "outcome": "review",
              "slots": 2
            },
            {
              "row": 3,
              "outcome": "review",
              "slots": 2
            },
            {
              "row": 4,
              "outcome": "correct",
              "slots": 2
            }
          ]
        },
        "majority3": {
          "correct": 2,
          "wrong": 2,
          "review": 0,
          "requested_slots": 12,
          "rows": [
            {
              "row": 1,
              "outcome": "wrong",
              "slots": 3
            },
            {
              "row": 2,
              "outcome": "wrong",
              "slots": 3
            },
            {
              "row": 3,
              "outcome": "correct",
              "slots": 3
            },
            {
              "row": 4,
              "outcome": "correct",
              "slots": 3
            }
          ]
        },
        "tiebreak": {
          "correct": 2,
          "wrong": 2,
          "review": 0,
          "requested_slots": 11,
          "rows": [
            {
              "row": 1,
              "outcome": "wrong",
              "slots": 3
            },
            {
              "row": 2,
              "outcome": "wrong",
              "slots": 3
            },
            {
              "row": 3,
              "outcome": "correct",
              "slots": 3
            },
            {
              "row": 4,
              "outcome": "correct",
              "slots": 2
            }
          ]
        }
      }
    }
  }
};
