const trials = {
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
  }
};
