CREATE TABLE `review_sets` (
	`suite` text NOT NULL,
	`reviewer` text NOT NULL,
	`indices` text NOT NULL,
	`expires` integer NOT NULL
);
--> statement-breakpoint
CREATE UNIQUE INDEX `one_review_set` ON `review_sets` (`suite`,`reviewer`);